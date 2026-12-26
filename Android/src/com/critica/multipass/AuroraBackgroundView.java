package com.critica.multipass;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.RadialGradient;
import android.graphics.Shader;
import android.view.View;

/** Soft aurora gradient background used by every screen. */
public class AuroraBackgroundView extends View {
    private final Themes.Theme theme;
    private final boolean newYear;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint dotPaint = new Paint(Paint.ANTI_ALIAS_FLAG);

    public AuroraBackgroundView(Context context, Themes.Theme theme, boolean newYear) {
        super(context);
        this.theme = theme;
        this.newYear = newYear;
    }

    @Override
    protected void onDraw(Canvas canvas) {
        int w = getWidth();
        int h = getHeight();
        if (w <= 0 || h <= 0) return;

        int top = blend(theme.bg, theme.accent, theme.light ? 0.06f : 0.10f);
        int bottom = blend(theme.bg, theme.surface, theme.light ? 0.35f : 0.45f);
        paint.setShader(new LinearGradient(0, 0, w, h, top, bottom, Shader.TileMode.CLAMP));
        canvas.drawRect(0, 0, w, h, paint);

        blob(canvas, w * 0.05f, h * 0.04f, w * 0.78f, theme.accent, theme.light ? 0x24 : 0x48);
        blob(canvas, w * 0.98f, h * 0.22f, w * 0.60f, theme.cyan, theme.light ? 0x1C : 0x36);
        blob(canvas, w * 0.45f, h * 1.02f, w * 0.86f, theme.accentHover, theme.light ? 0x18 : 0x30);
        blob(canvas, w * 0.80f, h * 0.78f, w * 0.55f, theme.accentLight, theme.light ? 0x12 : 0x22);

        if (newYear) {
            drawNewYear(canvas, w, h);
        }
    }

    private void blob(Canvas canvas, float cx, float cy, float radius, int color, int alpha) {
        paint.setShader(new RadialGradient(cx, cy, radius,
                new int[]{withAlpha(color, alpha), withAlpha(color, 0)}, null, Shader.TileMode.CLAMP));
        canvas.drawCircle(cx, cy, radius, paint);
    }

    private void drawNewYear(Canvas canvas, int w, int h) {
        int[] colors = {theme.warn, theme.error, theme.success, theme.cyan, theme.accentLight};
        for (int i = 0; i < 18; i++) {
            float x = w * ((i * 0.0731f + 0.03f) % 1f);
            float y = h * ((i * 0.137f + 0.02f) % 1f);
            float r = i % 3 == 0 ? 3.5f : 2.2f;
            dotPaint.setColor(withAlpha(colors[i % colors.length], newYearAlpha(i)));
            canvas.drawCircle(x, y, r, dotPaint);
        }
        int bulbs = 16;
        for (int i = 0; i < bulbs; i++) {
            float x = w * (0.04f + 0.92f * i / (bulbs - 1));
            float y = 10f + (float) (Math.sin(i * 0.9f) * 5f + 5f);
            dotPaint.setColor(withAlpha(colors[i % colors.length], 210));
            canvas.drawCircle(x, y, 4f, dotPaint);
            dotPaint.setColor(withAlpha(Color.WHITE, 150));
            canvas.drawCircle(x - 1.2f, y - 1.2f, 1.2f, dotPaint);
        }
    }

    private int newYearAlpha(int i) {
        return theme.light ? 100 + (i % 4) * 30 : 140 + (i % 4) * 28;
    }

    private static int withAlpha(int color, int alpha) {
        return (color & 0x00FFFFFF) | ((alpha & 0xFF) << 24);
    }

    private static int blend(int a, int b, float ratio) {
        float inv = 1f - ratio;
        int r = (int) (Color.red(a) * inv + Color.red(b) * ratio);
        int g = (int) (Color.green(a) * inv + Color.green(b) * ratio);
        int bl = (int) (Color.blue(a) * inv + Color.blue(b) * ratio);
        return Color.rgb(Math.min(255, r), Math.min(255, g), Math.min(255, bl));
    }
}
