using Godot;
using System.Text.Json;

namespace Sts2Headless;

internal sealed class AdvicePanel
{
    private sealed record Row(string Name, string Probability, string Hint, (string Text, Color Ink)[] Spans);
    private sealed record Placement(float Horizontal, float Top, bool Compact);

    private readonly SystemFont font = new() { FontNames = new[] { "Malgun Gothic", "Noto Sans CJK KR" } };
    private readonly StyleBoxFlat background = new()
    {
        BgColor = new Color("0d1925ed"),
        BorderColor = new Color("466479"),
        BorderWidthTop = 1, BorderWidthBottom = 1, BorderWidthLeft = 1, BorderWidthRight = 1,
        CornerRadiusTopLeft = 12, CornerRadiusTopRight = 12,
        CornerRadiusBottomLeft = 12, CornerRadiusBottomRight = 12
    };
    private static readonly Color Mint = new("72ffd1");
    private static readonly Color Gold = new("ffde7d");
    private static readonly Color White = new("edf4fb");
    private static readonly Color Gray = new("b1c4d5");
    private static readonly Color Probability = new("c3b9ef");
    private readonly List<Row> rows = new();
    private readonly List<string> plays = new();
    private readonly List<string> tips = new();
    private string stage = "";
    private string party = "";
    private const float Width = 464, CompactWidth = 166, HeaderHeight = 44;
    private readonly Control canvas;
    private readonly Control header = new()
    {
        Name = "AdviceHeader", Visible = false, MouseFilter = Control.MouseFilterEnum.Stop,
        MouseDefaultCursorShape = Control.CursorShape.Move, TooltipText = "드래그해서 이동"
    };
    private readonly Button toggle = new()
    {
        Name = "Fold", Flat = true, SelfModulate = Colors.Transparent,
        FocusMode = Control.FocusModeEnum.None, MouseFilter = Control.MouseFilterEnum.Stop,
        MouseDefaultCursorShape = Control.CursorShape.PointingHand, TooltipText = "설명 접기"
    };
    private readonly string positionFile;
    private Placement? placement;
    private Vector2? legacyCorner;
    private Vector2? dragOffset;
    private bool folded;
    private float scale;
    private float panelHeight;

    public AdvicePanel(Control canvas, string directory)
    {
        this.canvas = canvas;
        positionFile = Path.Combine(directory, "panel-position.json");
        try
        {
            if (File.Exists(positionFile))
            {
                using var saved = JsonDocument.Parse(File.ReadAllText(positionFile));
                var value = saved.RootElement;
                if (value.ValueKind == JsonValueKind.Array)
                {
                    // v0.3.3 stored the upper-right corner as a fraction of the viewport.
                    if (value.Deserialize<float[]>() is [>= 0 and <= 1, >= 0 and <= 1] point)
                        legacyCorner = new Vector2(point[0], point[1]);
                }
                else if (value.Deserialize<Placement>() is { Horizontal: >= 0 and <= 1, Top: >= 0 and <= 1 } point)
                    placement = point;
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException)
        {
            GD.PushWarning("SpireLab panel: " + ex.Message);
        }
        canvas.AddChild(header);
        header.AddChild(toggle);
        header.GuiInput += HandleDrag;
        canvas.Resized += canvas.QueueRedraw;
        var window = canvas.GetWindow();
        window.FocusExited += EndDrag;
        header.TreeExiting += () =>
        {
            EndDrag();
            canvas.Resized -= canvas.QueueRedraw;
            window.FocusExited -= EndDrag;
        };
        toggle.Pressed += () =>
        {
            folded = !folded;
            toggle.TooltipText = folded ? "설명 펼치기" : "설명 접기";
            canvas.QueueRedraw();
        };
        toggle.MouseEntered += canvas.QueueRedraw;
        toggle.MouseExited += canvas.QueueRedraw;
    }

    public void Hide()
    {
        EndDrag();
        header.Hide();
    }

    private void EndDrag()
    {
        if (!dragOffset.HasValue) return;
        dragOffset = null;
        if (placement == null) return;
        try
        {
            string temporary = positionFile + ".tmp";
            File.WriteAllText(temporary, JsonSerializer.Serialize(placement));
            File.Move(temporary, positionFile, true);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            GD.PushWarning("SpireLab panel: " + ex.Message);
        }
    }

    private Vector2 ClampPosition(Vector2 position)
    {
        Vector2 size = new(header.Size.X, panelHeight * scale);
        return position.Clamp(Vector2.Zero, (canvas.Size - size).Max(Vector2.Zero));
    }

    private void HandleDrag(InputEvent input)
    {
        if (input is InputEventMouseButton { ButtonIndex: MouseButton.Left } button)
        {
            if (button.Pressed) dragOffset = button.Position;
            else EndDrag();
        }
        else if (input is InputEventMouseMotion motion && dragOffset is Vector2 offset)
        {
            if (!motion.ButtonMask.HasFlag(MouseButtonMask.Left)) { EndDrag(); return; }
            var position = ClampPosition(header.Position + motion.Position - offset);
            placement = new Placement(position.X / (canvas.Size.X - header.Size.X),
                                      position.Y / canvas.Size.Y, folded);
            canvas.QueueRedraw();
        }
    }

    public void Read(JsonElement advice, int orderCount)
    {
        rows.Clear();
        plays.Clear();
        tips.Clear();
        if (!advice.TryGetProperty("panel", out var panel)) return;
        stage = Text(panel, "stage");
        party = panel.TryGetProperty("party", out var seat) ? seat.GetString() ?? "" : "";
        if (panel.TryGetProperty("tips", out var lines))
            foreach (var line in lines.EnumerateArray().Take(2))
                tips.Add(line.GetString() ?? "");
        foreach (var item in panel.GetProperty("rows").EnumerateArray().Take(stage == "지도" ? 7 : 5))
        {
            var spans = item.TryGetProperty("spans", out var parts)
                ? parts.EnumerateArray().Select(p => (Text(p,"text"), Color.FromString(Text(p,"color"), Gray))).ToArray()
                : Array.Empty<(string, Color)>();
            var hint = Text(item, "hint");
            if (stage == "이벤트") hint = WrapEvent(hint);
            rows.Add(new Row(Text(item, "name"), Text(item, "probability"), hint, spans));
        }

        var steps = panel.GetProperty("plays");
        if (orderCount > 1 && steps.GetArrayLength() == orderCount)
            foreach (var step in steps.EnumerateArray()) plays.Add(step.GetString() ?? "");
    }

    private static string Text(JsonElement value, string key) =>
        (value.GetProperty(key).GetString() ?? "").ReplaceLineEndings(" ");

    public void Draw(string storage, string? notice = null)
    {
        if ((rows.Count == 0 && notice == null) || canvas.Size.X < 1 || canvas.Size.Y < 1)
        {
            Hide();
            return;
        }
        float width = folded ? CompactWidth : Width;
        panelHeight = HeaderHeight;
        if (!folded && notice == null)
        {
            panelHeight += 16 + rows.Sum(RowHeight);
            panelHeight += 30 * tips.Count;
            if (plays.Count > 0) panelHeight += 39 + 30 * plays.Count;
        }
        scale = Mathf.Min(canvas.Size.X / 1600, canvas.Size.Y / 1000);
        // Anchor the upper right corner so folding leaves the toggle under the pointer.
        Vector2 corner = legacyCorner * canvas.Size ?? new Vector2(canvas.Size.X - 24 * scale, canvas.Size.Y * .13f);
        if (placement is { } saved)
        {
            float savedWidth = (saved.Compact ? CompactWidth : Width) * scale;
            corner = new Vector2(savedWidth + (canvas.Size.X - savedWidth) * saved.Horizontal,
                                 saved.Top * canvas.Size.Y);
        }
        header.Size = new Vector2(width, HeaderHeight) * scale;
        header.Position = ClampPosition(corner - new Vector2(header.Size.X, 0));
        toggle.Size = Vector2.One * HeaderHeight * scale;
        toggle.Position = new Vector2(header.Size.X - toggle.Size.X, 0);
        header.Show();
        canvas.DrawSetTransform(header.Position, 0, Vector2.One * scale);
        try
        {
            canvas.DrawStyleBox(background, new Rect2(0, 0, width, panelHeight));
            DrawHeader(width);
            if (folded || notice != null)
            {
                Label(canvas, folded ? "SpireLab" : notice!, 34, 29, 18, Mint, width - 80);
                return;
            }
            Label(canvas, stage + "  ·  " + (party.Length == 0 ? "추천 행동" : party), 32, 29, 18, Mint, 153);
            string save = storage switch
            {
                "normal" => "일반 세이브 · 원본",
                "modded" => "모드 세이브",
                _ => ""
            };
            Label(canvas, save, 192, 28, 15, Gray, 138);
            Label(canvas, "추천 비중", 330, 28, 15, Gray, 82, HorizontalAlignment.Right);
            float top = HeaderHeight;
            foreach (var tip in tips)
            {
                Label(canvas, tip, 18, top + 20, 17, Gold, width - 36);
                top += 30;
            }
            for (int i = 0; i < rows.Count; i++)
            {
                Row row = rows[i];
                Color color = i == 0 ? Mint : White;
                int h = RowHeight(row);
                if (i == 0) canvas.DrawRect(new Rect2(8, top, width - 16, h), new Color("23463f"));
                Label(canvas, (i + 1).ToString(), 18, top + 24, 18, color, 23);
                Label(canvas, row.Name, 44, top + 24, 19, color, 327);
                Label(canvas, row.Probability, 373, top + 24, 18, Probability, 72, HorizontalAlignment.Right);
                if (row.Hint.Contains('\n'))
                {
                    float y = top + 47;
                    foreach (string line in row.Hint.Split('\n'))
                    {
                        Label(canvas, line, 44, y, 16, Gray, 401);
                        y += 22;
                    }
                }
                else if (row.Hint.Length > 0)
                    DrawHint(row, top + 47);
                top += h;
            }
            if (plays.Count == 0) return;
            canvas.DrawLine(new Vector2(18, top + 4), new Vector2(width - 18, top + 4), new Color("395263"));
            Label(canvas, "카드 사용 순서", 18, top + 30, 17, Gold, 250);
            top += 39;
            for (int i = 0; i < plays.Count; i++)
            {
                canvas.DrawCircle(new Vector2(28, top + 15), 11, i == 0 ? Mint : Gold);
                Label(canvas, (i + 1).ToString(), 17, top + 21, 16, Colors.Black, 22, HorizontalAlignment.Center);
                Label(canvas, plays[i], 49, top + 21, 17, White, 395);
                top += 30;
            }
        }
        finally
        {
            // Subsequent card outlines use the original canvas transform.
            canvas.DrawSetTransform(Vector2.Zero, 0, Vector2.One);
        }
    }

    private static int RowHeight(Row row) => row.Hint.Length == 0 ? 36 : 58 + 22 * row.Hint.Count(c => c == '\n');

    private string WrapEvent(string hint)
    {
        var lines = new List<string>();
        while (lines.Count < 2 && font.GetStringSize(hint, fontSize: 16).X > 401)
        {
            int end = 1;
            while (end < hint.Length && font.GetStringSize(hint[..(end + 1)], fontSize: 16).X <= 401) end++;
            int space = hint.LastIndexOf(' ', end - 1);
            if (space > end / 2) end = space;
            lines.Add(hint[..end]);
            hint = hint[end..].TrimStart();
        }
        lines.Add(hint);
        return string.Join("\n", lines);
    }

    private void DrawHint(Row row, float baseline)
    {
        const float width = 401;
        int size = 16;
        float Measure(string text) => font.GetStringSize(text, fontSize: size).X;
        if (row.Spans.Length > 0 && row.Spans.Sum(s => Measure(s.Text)) > width) size--;
        if (row.Spans.Length == 0 || row.Spans.Sum(s => Measure(s.Text)) > width)
        {
            Label(canvas, row.Hint, 44, baseline, size, Gray, width);
            return;
        }
        float x = 44;
        foreach (var span in row.Spans)
        {
            canvas.DrawString(font, new Vector2(x, baseline), span.Text,
                              HorizontalAlignment.Left, -1, size, span.Ink);
            x += Measure(span.Text);
        }
    }

    private void DrawHeader(float width)
    {
        for (int row = -1; row <= 1; row++)
            for (int col = 0; col < 2; col++)
                canvas.DrawCircle(new Vector2(13 + 6 * col, 22 + 6 * row), 1.55f, Gray);
        Vector2 center = new(width - 22, 22);
        canvas.DrawCircle(center, 14, toggle.IsHovered() ? new Color("37645d") : new Color("243b4b"));
        float dy = folded ? 3 : -3;
        canvas.DrawPolyline(new[] { center + new Vector2(-6, -dy), center + new Vector2(0, dy),
            center + new Vector2(6, -dy) }, Mint, 2, true);
    }

    private void Label(Control canvas, string text, float x, float y, int size,
                       Color color, float width, HorizontalAlignment align = HorizontalAlignment.Left)
    {
        float Measure(string s) => font.GetStringSize(s, fontSize: size).X;
        while (size > 15 && Measure(text) > width) size--;
        if (Measure(text) > width)
        {
            int left = 0, right = text.Length;
            while (left + 1 < right)
            {
                int mid = (left + right) / 2;
                if (Measure(text[..mid] + "…") <= width) left = mid;
                else right = mid;
            }
            text = text[..left] + "…";
        }
        canvas.DrawString(font, new Vector2(x, y), text, align, width, size, color);
    }
}
