using System;
using System.IO;

public static class OrthographicRaster {
    private static float Edge(float ax, float ay, float bx, float by, float x, float y) {
        return (bx - ax) * (y - ay) - (by - ay) * (x - ax);
    }

    public static void Draw(string input, string output, int width, int height) {
        byte[] shade = new byte[width * height];
        byte[] mask = new byte[shade.Length];
        float[] depth = new float[shade.Length];
        for (int i = 0; i < depth.Length; i++) depth[i] = float.NegativeInfinity;
        using (var file = new BinaryReader(File.OpenRead(input))) {
            int count = file.ReadInt32();
            int faces = file.ReadInt32();
            float[] data = new float[4 * count];
            for (int i = 0; i < data.Length; i++) data[i] = file.ReadSingle();
            for (int i = 0; i < faces; i++) {
                int a = 4 * file.ReadInt32(), b = 4 * file.ReadInt32(), c = 4 * file.ReadInt32();
                float ax = data[a], ay = data[a+1], bx = data[b], by = data[b+1], cx = data[c], cy = data[c+1];
                float area = Edge(ax, ay, bx, by, cx, cy);
                if (Math.Abs(area) < 1e-8f) continue;
                float sign = Math.Sign(area), ratio = 1 / Math.Abs(area);
                int x0 = Math.Max(0, (int)Math.Ceiling(Math.Min(ax, Math.Min(bx, cx)) - .5));
                int x1 = Math.Min(width - 1, (int)Math.Floor(Math.Max(ax, Math.Max(bx, cx)) - .5));
                int y0 = Math.Max(0, (int)Math.Ceiling(Math.Min(ay, Math.Min(by, cy)) - .5));
                int y1 = Math.Min(height - 1, (int)Math.Floor(Math.Max(ay, Math.Max(by, cy)) - .5));
                for (int y = y0; y <= y1; y++) {
                    for (int x = x0; x <= x1; x++) {
                        float ea = sign * Edge(bx, by, cx, cy, x + .5f, y + .5f);
                        float eb = sign * Edge(cx, cy, ax, ay, x + .5f, y + .5f);
                        float ec = sign * Edge(ax, ay, bx, by, x + .5f, y + .5f);
                        if (ea < 0 || eb < 0 || ec < 0) continue;
                        float z = ratio * (ea * data[a+2] + eb * data[b+2] + ec * data[c+2]);
                        int p = y * width + x;
                        if (z <= depth[p]) continue;
                        depth[p] = z;
                        shade[p] = (byte)Math.Min(255, Math.Max(0, ratio * (ea * data[a+3] + eb * data[b+3] + ec * data[c+3])));
                        mask[p] = 255;
                    }
                }
            }
        }
        using (var file = File.Create(output)) {
            file.Write(shade, 0, shade.Length);
            file.Write(mask, 0, mask.Length);
        }
    }
}
