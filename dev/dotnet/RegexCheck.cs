// Compiles every regex literal that dev/ps_audit.py collected, with the .NET regex engine PowerShell uses.
//
//   python3 -I dev/ps_audit.py Fettle.ps1 --json audit.json
//   csc RegexCheck.cs (C# 7.3 or later, referencing System.Text.Json), then run it with audit.json
//
// Prints each pattern that does not compile and exits 1 if any fails. Patterns are compiled with IgnoreCase,
// as -match, -replace and -split use it by default.
using System;
using System.IO;
using System.Text.Json;
using System.Text.RegularExpressions;

public static class RegexCheck
{
    // args[0]: the audit JSON. Compiles each pattern; exit code 1 when
    // any fails.
    public static int Main(string[] args)
    {
        using (JsonDocument doc = JsonDocument.Parse(File.ReadAllText(args[0])))
        {
            int bad = 0, n = 0;
            foreach (JsonElement r in doc.RootElement.GetProperty("regexes").EnumerateArray())
            {
                n++;
                string p = r.GetProperty("pattern").GetString();
                try { new Regex(p, RegexOptions.IgnoreCase); }
                catch (ArgumentException e) { bad++; Console.WriteLine("REGEX " + r.GetProperty("line").GetInt32() + " " + r.GetProperty("op").GetString() + ": " + e.Message); }
            }
            Console.WriteLine(n + " regex literals compiled, " + bad + " failed");
            return bad == 0 ? 0 : 1;
        }
    }
}
