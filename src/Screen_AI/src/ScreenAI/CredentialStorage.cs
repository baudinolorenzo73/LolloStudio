using System.Runtime.Versioning;
using System.Security.Cryptography;
using System.Text;

namespace ScreenAI;

[SupportedOSPlatform("windows")]
internal static class CredentialStorage
{
    internal const string Header = "SCREENAI-DPAPI-1:";

    public static string Read(string path)
    {
        string contents = File.ReadAllText(path);
        if (!contents.StartsWith(Header, StringComparison.Ordinal)) return contents;
        byte[] ciphertext = Convert.FromBase64String(contents[Header.Length..].Trim());
        byte[] plaintext = ProtectedData.Unprotect(ciphertext, null, DataProtectionScope.CurrentUser);
        try { return Encoding.UTF8.GetString(plaintext); }
        finally { CryptographicOperations.ZeroMemory(plaintext); }
    }

    public static void ProtectLocalFile(string path)
    {
        if (!File.Exists(path)) return;
        string contents = File.ReadAllText(path);
        if (contents.StartsWith(Header, StringComparison.Ordinal)) return;
        byte[] plaintext = Encoding.UTF8.GetBytes(contents);
        try
        {
            byte[] ciphertext = ProtectedData.Protect(plaintext, null, DataProtectionScope.CurrentUser);
            string staging = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try
            {
                File.WriteAllText(staging, Header + Convert.ToBase64String(ciphertext));
                File.Replace(staging, path, null);
            }
            finally { File.Delete(staging); }
        }
        finally { CryptographicOperations.ZeroMemory(plaintext); }
    }
}
