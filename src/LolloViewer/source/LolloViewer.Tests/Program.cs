using LolloViewer;

var root = Path.Combine(Path.GetTempPath(), "LolloViewer-tests-" + Guid.NewGuid().ToString("N"));
var source = Path.Combine(root, "source");
var destination = Path.Combine(root, "destination");
Directory.CreateDirectory(source);
Directory.CreateDirectory(destination);
try
{
    File.WriteAllText(Path.Combine(source, "b.PNG"), "second");
    File.WriteAllText(Path.Combine(source, "a.webp"), "first");
    File.WriteAllText(Path.Combine(source, "ignore.txt"), "ignored");
    File.WriteAllText(Path.Combine(source, "c.HEIC"), "third");
    var listed = ImageFiles.InFolder(source).Select(Path.GetFileName).ToArray();
    Check(listed.SequenceEqual(new[] { "a.webp", "b.PNG", "c.HEIC" }), "catalogo e ordinamento");
    var original = Path.Combine(source, "a.webp");
    var first = ImageFiles.CopyWithoutOverwrite(original, destination);
    var second = ImageFiles.CopyWithoutOverwrite(original, destination);
    Check(Path.GetFileName(first) == "a.webp" && Path.GetFileName(second) == "a (1).webp", "nomi senza sovrascrittura");
    Check(File.ReadAllText(original) == "first" && File.ReadAllText(first) == "first" && File.ReadAllText(second) == "first", "copie e originale integri");
    var same = ImageFiles.CopyWithoutOverwrite(original, source);
    Check(Path.GetFileName(same) == "a (1).webp" && File.ReadAllText(original) == "first", "sorgente uguale alla destinazione");
    Check(ImageFiles.InFolder(Path.Combine(root, "missing")).Count == 0, "cartella inesistente");
    File.WriteAllText(Path.Combine(destination, "other-name.webp"), "first");
    var before = Directory.GetFiles(destination).Length;
    var duplicate = ImageFiles.CopyIfNew(original, destination);
    Check(duplicate.Duplicate && duplicate.Path is null && Directory.GetFiles(destination).Length == before, "duplicato identico con altro nome saltato");
    File.WriteAllText(Path.Combine(source, "different.webp"), "new content");
    File.WriteAllText(Path.Combine(destination, "different.webp"), "old content");
    var distinct = ImageFiles.CopyIfNew(Path.Combine(source, "different.webp"), destination);
    Check(!distinct.Duplicate && Path.GetFileName(distinct.Path) == "different (1).webp", "stesso nome ma contenuto diverso copiato");
    Console.WriteLine("7 controlli superati.");
}
finally { Directory.Delete(root, true); }

static void Check(bool condition, string name)
{
    if (!condition) throw new Exception("Controllo fallito: " + name);
}
