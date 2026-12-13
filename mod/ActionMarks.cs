using Godot;

namespace Sts2Headless;

internal sealed class ActionMarks
{
    private static readonly Color Ink = new("11202a");
    private static readonly Color Mint = new("72ffd1");
    private static readonly Color Gold = new("ffde7d");
    private readonly List<(Vector2 Center, float Radius)> costs = new();
    private readonly List<(Vector2 Center, float Radius, Color Color, int Order)> badges = new();

    public void Begin()
    {
        costs.Clear();
        badges.Clear();
    }

    public void ProtectCost(Control canvas, Control? node)
    {
        if (Frame(canvas, node, out var p, out var x, out var y))
            costs.Add((p+x*.07f+y*.05f, x.Length()*.145f));
    }

    // Clip even a neighboring card's outline as it passes over an energy icon.
    private void Edge(Control canvas, Vector2 a, Vector2 b, Color color, float scale, int from = 0)
    {
        float length = a.DistanceTo(b);
        if (length < 1) return;
        var dir = (b-a)/length;
        for (int i=from; i<costs.Count; i++)
        {
            var (center, radius) = costs[i];
            float mid = (center-a).Dot(dir);
            float halfSq = radius*radius - (a+dir*mid).DistanceSquaredTo(center);
            if (halfSq <= 0) continue;
            float half = Mathf.Sqrt(halfSq);
            if (mid-half >= length || mid+half <= 0) continue;
            if (mid-half > 0) Edge(canvas,a,a+dir*(mid-half),color,scale,i+1);
            if (mid+half < length) Edge(canvas,a+dir*(mid+half),b,color,scale,i+1);
            return;
        }
        canvas.DrawLine(a,b,Ink,6*scale,true);
        canvas.DrawLine(a,b,color,3*scale,true);
    }

    // Convert all four corners, including the canvas transform of animated hands.
    private static bool Frame(Control canvas, Control? node, out Vector2 origin, out Vector2 x, out Vector2 y)
    {
        origin = x = y = Vector2.Zero;
        if (node == null || !GodotObject.IsInstanceValid(node) || !node.IsVisibleInTree()) return false;
        var t = canvas.GetGlobalTransformWithCanvas().AffineInverse() * node.GetGlobalTransformWithCanvas();
        origin = t.Origin;
        x = t.X * node.Size.X;
        y = t.Y * node.Size.Y;
        return x.Length() >= 16 && y.Length() >= 16;
    }

    public void Card(Control canvas, Control? node, int order)
    {
        if (!Frame(canvas, node, out var p, out var x, out var y)) return;
        var color = order == 1 ? Mint : Gold;
        float scale = Mathf.Clamp(canvas.GetViewportRect().Size.Y / 1080f, .7f, 1.6f);
        float r = Mathf.Min(17 * scale, x.Length() * .12f);
        var right = x.Normalized();
        var down = y.Normalized();
        // Leave the cost corner clear. Place the badge above the right edge so
        // it does not cover the next card's cost when the hand overlaps.
        float gap = Mathf.Min(3 * r, x.Length() * .24f);
        var border = new[] { p + right * gap, p+x, p+x+y, p+y, p+down*gap };
        for (int i=1;i<border.Length;i++) Edge(canvas,border[i-1],border[i],color,scale);
        var anchor = p+x-right*(1.6f*r);
        var center = anchor - down*(1.9f*r);
        if (center.Y < r+3*scale) center = anchor + down*(1.25f*r);
        for (int step=0;step<10;step++)
        {
            if (!costs.Any(c=>center.DistanceTo(c.Center)<c.Radius+r+3*scale)
                && !badges.Any(c=>center.DistanceTo(c.Center)<c.Radius+r+4*scale)) break;
            center += (anchor.Y < 6*r ? Vector2.Down : Vector2.Up)*r*.65f;
        }
        Edge(canvas,anchor,center,color,scale);
        badges.Add((center,r,color,order));
    }

    public void DrawBadges(Control canvas)
    {
        float scale = Mathf.Clamp(canvas.GetViewportRect().Size.Y / 1080f, .7f, 1.6f);
        foreach (var (center,r,color,order) in badges)
            Badge(canvas,center,r,color,order,scale);
    }

    private static void Badge(Control canvas, Vector2 center, float r, Color color, int order, float scale)
    {
        canvas.DrawCircle(center, r+2*scale, Ink, true, -1, true);
        canvas.DrawCircle(center, r, color, true, -1, true);
        var font = ThemeDB.FallbackFont;
        int size = Mathf.Max(9, Mathf.RoundToInt(r * 1.36f));
        var baseline = center + Vector2.Down * ((font.GetAscent(size)-font.GetDescent(size)) * .5f);
        canvas.DrawString(font, baseline-Vector2.Right*r, order.ToString(),
                          HorizontalAlignment.Center, 2*r, size, Ink);
    }

    public static void Target(Control canvas, Control? node, bool friendly)
    {
        if (!Frame(canvas, node, out var p, out var x, out var y)) return;
        var color = friendly ? new Color("8cccf2") : new Color("ff9477");
        float scale = Mathf.Clamp(canvas.GetViewportRect().Size.Y / 1080f, .7f, 1.6f);
        float side = Mathf.Min(x.Length(),y.Length());
        float arm = Mathf.Min(25*scale, side*.22f);
        var u = x.Normalized()*arm;
        var v = y.Normalized()*arm;
        void Corner(Vector2 at, Vector2 a, Vector2 b)
        {
            var line = new[] {at+a, at, at+b};
            canvas.DrawPolyline(line, Ink, 8*scale, true);
            canvas.DrawPolyline(line, color, 4*scale, true);
        }
        Corner(p,u,v);
        Corner(p+x,-u,v);
        Corner(p+y,u,-v);
        Corner(p+x+y,-u,-v);

        // Keep the center fixed. Only the translucent halo pulses. The symbol
        // uses geometry so it stays aligned regardless of the fallback font.
        float r = Mathf.Min(19*scale, side*.17f);
        var top = p+x*.5f;
        if (y.Y < 0) top += y;
        var c = top + Vector2.Down*(r+3*scale);
        float pulse = .5f+.5f*Mathf.Sin((Time.GetTicksMsec()%1800)*Mathf.Tau/1800f);
        canvas.DrawCircle(c, r*(1.34f+.15f*pulse), new Color(color,.13f+.07f*pulse), true, -1, true);
        var dx = Vector2.Right*r;
        var dy = Vector2.Down*r;
        canvas.DrawColoredPolygon(new[] {c-dx*.64f+dy*.68f,c+dx*.64f+dy*.68f,c+dy*1.62f},Ink);
        canvas.DrawCircle(c,r+2*scale,Ink,true,-1,true);
        canvas.DrawColoredPolygon(new[] {c-dx*.5f+dy*.66f,c+dx*.5f+dy*.66f,c+dy*1.42f},color);
        canvas.DrawCircle(c,r,color,true,-1,true);
        if (friendly)
        {
            canvas.DrawLine(c-dx*.55f,c+dx*.55f,Ink,r*.24f,true);
            canvas.DrawLine(c-dy*.55f,c+dy*.55f,Ink,r*.24f,true);
        }
        else
        {
            canvas.DrawLine(c-dy*.59f,c+dy*.14f,Ink,r*.26f,true);
            canvas.DrawCircle(c+dy*.46f,r*.15f,Ink,true,-1,true);
        }
    }
}
