using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

// Lo comun a Instalar.exe y a instalar.ps1: mirar que la ISO sea la PAL y enlazarla sin copiarla si esta en la misma unidad.
public static class Disco
{
    public const string Pal = "SCES_519.71";

    // El programa que arranca el disco (SCES_519.71), "" si es un disco de PS2 raro, null si no es una ISO.
    public static string Codigo(string iso)
    {
        using (var f = new FileStream(iso, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
        {
            var v = Lee(f, 16L * 2048, 2048);
            if (v == null || Encoding.ASCII.GetString(v, 1, 5) != "CD001") return null;
            var raiz = Lee(f, BitConverter.ToUInt32(v, 158) * 2048L, (int)Math.Min(BitConverter.ToUInt32(v, 166), 1u << 20));
            if (raiz == null) return null;
            for (int p = 0; p + 34 < raiz.Length;)
            {
                int largo = raiz[p];
                if (largo == 0) { p = (p / 2048 + 1) * 2048; continue; }
                int n = raiz[p + 32];
                if (p + 33 + n > raiz.Length) break;
                if (Encoding.ASCII.GetString(raiz, p + 33, n).StartsWith("SYSTEM.CNF", StringComparison.OrdinalIgnoreCase))
                {
                    var c = Lee(f, BitConverter.ToUInt32(raiz, p + 2) * 2048L, (int)Math.Min(BitConverter.ToUInt32(raiz, p + 10), 4096u));
                    var m = c == null ? null : System.Text.RegularExpressions.Regex.Match(Encoding.ASCII.GetString(c), @"[A-Z]{4}_\d{3}\.\d{2}");
                    return m != null && m.Success ? m.Value : "";
                }
                p += largo;
            }
            return "";
        }
    }

    static byte[] Lee(FileStream f, long donde, int cuanto)
    {
        if (donde + cuanto > f.Length) return null;
        var b = new byte[cuanto];
        f.Position = donde;
        for (int n = 0; n < cuanto;) { int k = f.Read(b, n, cuanto - n); if (k <= 0) return null; n += k; }
        return b;
    }

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool CreateHardLink(string nuevo, string existente, IntPtr nada);
    public static bool Enlaza(string existente, string nuevo) { return CreateHardLink(nuevo, existente, IntPtr.Zero); }
}
