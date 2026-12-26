package com.critica.multipass;

import android.content.Context;
import android.content.res.AssetManager;
import android.graphics.Color;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/** Loads the 17 desktop themes for the Android UI. */
public class Themes {
    public static class Theme {
        public String id = "dark";
        public String name = "Liquid Glass";
        public boolean light;
        public int bg, surface, surfaceHi, input, border, borderHi, text, muted, accent,
                accentHover, accentLight, accentSoft, onAccent, cyan, success, error, warn,
                dangerBg, dangerBorder, track;
    }

    public static List<Theme> load(Context ctx) {
        List<Theme> result = new ArrayList<>();
        try {
            AssetManager assets = ctx.getAssets();
            String json;
            try (InputStream in = assets.open("themes.json")) {
                ByteArrayOutputStream out = new ByteArrayOutputStream();
                byte[] buf = new byte[4096];
                int n;
                while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
                json = new String(out.toByteArray(), StandardCharsets.UTF_8);
            }
            JSONObject root = new JSONObject(json);
            JSONArray order = root.getJSONArray("order");
            JSONObject names = root.getJSONObject("names");
            JSONObject bases = root.getJSONObject("base");
            JSONObject palettes = root.getJSONObject("palettes");
            for (int i = 0; i < order.length(); i++) {
                String id = order.getString(i);
                Theme t = new Theme();
                t.id = id;
                t.name = names.optString(id, id);
                t.light = "light".equalsIgnoreCase(bases.optString(id, "dark"));
                JSONObject p = palettes.optJSONObject(id);
                if (p == null) p = new JSONObject();
                t.bg = color(p, "BG", "#0D0B18");
                t.surface = color(p, "SURFACE", "#151326");
                t.surfaceHi = color(p, "SURFACE_HI", "#1F1B36");
                t.input = color(p, "INPUT", "#1B1830");
                t.border = color(p, "BORDER", "#3A335C");
                t.borderHi = color(p, "BORDER_HI", "#5E50A0");
                t.text = color(p, "TEXT", "#F7F5FF");
                t.muted = color(p, "MUTED", "#A7A0C4");
                t.accent = color(p, "ACCENT", "#B49CFF");
                t.accentHover = color(p, "ACCENT_HOVER", "#9B7CF8");
                t.accentLight = color(p, "ACCENT_LIGHT", "#D7CBFF");
                t.accentSoft = color(p, "ACCENT_SOFT", "#2A2248");
                t.onAccent = color(p, "ON_ACCENT", "#100C1E");
                t.cyan = color(p, "CYAN", "#8BE9FD");
                t.success = color(p, "SUCCESS", "#8EF0B0");
                t.error = color(p, "ERROR", "#FF9B9B");
                t.warn = color(p, "WARN", "#FFE08A");
                t.dangerBg = color(p, "DANGER_BG", "#321A24");
                t.dangerBorder = color(p, "DANGER_BORDER", "#7A3A52");
                t.track = color(p, "TRACK", "#2A2447");
                result.add(t);
            }
        } catch (Exception ignored) {
        }
        if (result.isEmpty()) {
            result.add(fallback());
        }
        return result;
    }

    private static Theme fallback() {
        Theme t = new Theme();
        t.bg = 0xFF0D0B18;
        t.surface = 0xFF151326;
        t.surfaceHi = 0xFF1F1B36;
        t.input = 0xFF1B1830;
        t.border = 0xFF3A335C;
        t.borderHi = 0xFF5E50A0;
        t.text = 0xFFF7F5FF;
        t.muted = 0xFFA7A0C4;
        t.accent = 0xFFB49CFF;
        t.accentHover = 0xFF9B7CF8;
        t.accentLight = 0xFFD7CBFF;
        t.accentSoft = 0xFF2A2248;
        t.onAccent = 0xFF100C1E;
        t.cyan = 0xFF8BE9FD;
        t.success = 0xFF8EF0B0;
        t.error = 0xFFFF9B9B;
        t.warn = 0xFFFFE08A;
        t.dangerBg = 0xFF321A24;
        t.dangerBorder = 0xFF7A3A52;
        t.track = 0xFF2A2447;
        return t;
    }

    private static int color(JSONObject o, String key, String fallback) {
        try {
            return Color.parseColor(o.optString(key, fallback));
        } catch (Exception ex) {
            try {
                return Color.parseColor(fallback);
            } catch (Exception ignored) {
                return 0xFF000000;
            }
        }
    }
}
