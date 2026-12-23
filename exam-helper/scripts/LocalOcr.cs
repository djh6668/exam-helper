using System;
using System.Text;
using Windows.Globalization;
using Windows.Graphics.Imaging;
using Windows.Media.Ocr;
using Windows.Storage.Streams;

class LocalOcr {
    static T Wait<T>(Windows.Foundation.IAsyncOperation<T> op) {
        while (op.Status == Windows.Foundation.AsyncStatus.Started)
            System.Threading.Thread.Sleep(10);
        return op.GetResults();
    }

    [MTAThread]
    static int Main(string[] args) {
        Console.OutputEncoding = new UTF8Encoding(false);
        try {
            var engine = OcrEngine.TryCreateFromLanguage(new Language(args[1]));
            if (engine == null) throw new Exception("Missing OCR language: " + args[1]);
            using (var stream = new InMemoryRandomAccessStream()) {
                using (var writer = new DataWriter(stream)) {
                    writer.WriteBytes(System.IO.File.ReadAllBytes(args[0]));
                    Wait(writer.StoreAsync());
                    writer.DetachStream();
                }
                stream.Seek(0);
                var decoder = Wait(BitmapDecoder.CreateAsync(stream));
                using (var image = Wait(decoder.GetSoftwareBitmapAsync())) {
                    foreach (var line in Wait(engine.RecognizeAsync(image)).Lines)
                        Console.WriteLine(line.Text);
                }
            }
            return 0;
        } catch (Exception ex) {
            Console.Error.WriteLine(ex.GetBaseException().Message);
            return 1;
        }
    }
}
