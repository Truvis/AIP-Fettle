// Replays the cliListCases corpus with .NET Regex.Split and String.Trim, and the start-up prefix rule of
// Test-FettleDynamicPattern, so the Python mirror and the engine agree on .NET semantics. Usage:
//   python3 -I dev/embed.py extract corpus corpus.json; csc SelCheck.cs; run it with corpus.json
using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using System.Text.RegularExpressions;
public static class SelCheck
{
    static readonly string[] Prefixes = { "startup.", "task.", "appx.", "winapp2." };
    // Test-FettleDynamicPattern in .NET: the text before the first wildcard
    // starts with a start-up prefix, or (only with a wildcard) is the start
    // of one.
    static bool Dynamic(string pattern)
    {
        string[] parts = new Regex("[*?\\[]", RegexOptions.IgnoreCase).Split(pattern, 2);
        string lit = parts[0];
        if (lit.Length == 0) return false;
        bool wild = parts.Length > 1;
        foreach (string d in Prefixes)
        {
            if (lit.StartsWith(d, StringComparison.OrdinalIgnoreCase)) return true;
            if (wild && d.StartsWith(lit, StringComparison.OrdinalIgnoreCase)) return true;
        }
        return false;
    }
    // Replays cliListCases (Regex.Split, then Trim, empty parts dropped)
    // and checks the dynamic rule; exit code 1 when any case fails.
    public static int Main(string[] args)
    {
        int bad = 0, n = 0;
        using (JsonDocument doc = JsonDocument.Parse(File.ReadAllText(args[0])))
        {
            foreach (JsonElement c in doc.RootElement.GetProperty("cliListCases").EnumerateArray())
            {
                n++;
                string rx = c.GetProperty("category").GetBoolean() ? ",(?!\\s)" : ",";
                List<string> got = new List<string>();
                foreach (JsonElement v in c.GetProperty("values").EnumerateArray())
                {
                    if (v.ValueKind == JsonValueKind.Null) continue;
                    foreach (string part in Regex.Split(v.GetString(), rx)) { string t = part.Trim(); if (t.Length > 0) got.Add(t); }
                }
                List<string> want = new List<string>();
                foreach (JsonElement e in c.GetProperty("expect").EnumerateArray()) want.Add(e.GetString());
                if (string.Join("|", got) != string.Join("|", want)) { bad++; Console.WriteLine("cli " + c.GetProperty("id").GetString() + ": got " + string.Join("|", got)); }
            }
        }
        string[][] dyn = {
            new[] { "task*", "True" }, new[] { "a", "False" }, new[] { "*x", "False" }, new[] { "startup.abc", "True" },
            new[] { "app*", "True" }, new[] { "app", "False" }, new[] { "APPX.Foo", "True" }, new[] { "winapp*", "True" },
            new[] { "win", "False" }, new[] { "browser.*.history", "False" }, new[] { "[s]tartup.x", "False" }, new[] { "Task*", "True" } };
        foreach (string[] d in dyn) { n++; if (Dynamic(d[0]).ToString() != d[1]) { bad++; Console.WriteLine("dynamic " + d[0] + ": got " + Dynamic(d[0])); } }
        Console.WriteLine(n + " .NET checks, " + bad + " failed");
        return bad == 0 ? 0 : 1;
    }
}
