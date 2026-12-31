package io.github.donttellmeimcute.mochi;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.content.res.ColorStateList;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;

import androidx.core.graphics.PathParser;

/** Small original line icons, shared dimensions and colors for the Android chrome. */
final class Style {
    static final int INK = 0xff592f46, SOFT = 0xff80596b, ROSE = 0xffc92763,
            BLUSH = 0xffffe2ed, MILK = 0xfffff7fa, WHITE = 0xffffffff;
    static final int FILL = ViewGroup.LayoutParams.MATCH_PARENT;
    static final int WRAP = ViewGroup.LayoutParams.WRAP_CONTENT;

    static int dp(Context c, int size) { return Math.round(size * c.getResources().getDisplayMetrics().density); }

    static LinearLayout line(Context c, boolean vertical) {
        LinearLayout box = new LinearLayout(c);
        box.setOrientation(vertical ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
        box.setGravity(Gravity.CENTER);
        return box;
    }

    static GradientDrawable surface(Context c, int color, int radius, int stroke) {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(color);
        shape.setCornerRadius(dp(c,radius));
        if (stroke != 0) shape.setStroke(dp(c,1), stroke);
        return shape;
    }

    static TextView text(Context c, String title, int size, int color, boolean bold) {
        TextView label = new TextView(c);
        label.setText(title);
        label.setTextColor(color);
        label.setTextSize(size);
        label.setGravity(Gravity.CENTER);
        if (bold) label.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        return label;
    }

    static <T extends View> T press(T v, String name, Runnable action) {
        v.setFocusable(true);
        if (name != null) v.setContentDescription(name);
        v.setForeground(new RippleDrawable(ColorStateList.valueOf(0x32d51e6e),
                null, surface(v.getContext(), WHITE, 20, 0)));
        v.setOnClickListener(event -> action.run());
        return v;
    }

    enum Icon {
        BACK("M15 5L8 12L15 19"),
        FORWARD("M9 5L16 12L9 19"),
        HOME("M2 11L12 2L22 11M5 9V21H10V14H14V21H19V9"),
        SHIELD("M12 2Q16 5 21 5V11Q21 18 12 22Q3 18 3 11V5Q8 5 12 2ZM8 11L11 14L16 9"),
        HISTORY("M3 5V11H9M4 10A8.5 8.5 0 1 1 5 17M12 7V12L16 14"),
        SETTINGS("M2 6H5M10 6H22M2 17H14M19 17H22M10 6A2.5 2.5 0 1 1 5 6A2.5 2.5 0 1 1 10 6M19 17A2.5 2.5 0 1 1 14 17A2.5 2.5 0 1 1 19 17"),
        BOOK("M12 6Q7 3 2 5V19Q7 17 12 20Q17 17 22 19V5Q17 3 12 6V20"),
        REFRESH("M20 3V9H14M20 9A8.5 8.5 0 1 0 20 15"),
        SEARCH("M17 10A7 7 0 1 1 3 10A7 7 0 1 1 17 10M15 15L21 21"),
        HEART("M12 21L4 13C-3 4 8 0 12 7C16 0 27 4 20 13Z"),
        STAR("M12 2L15.2 8.5L22 9.4L17 14.1L18.4 21L12 17.6L5.6 21L7 14.1L2 9.4L8.8 8.5Z"),
        GO("M3 12H21M14 5L21 12L14 19"),
        CLOSE("M5 5L19 19M5 19L19 5"),
        ADD("M4 12H20M12 4V20"),
        PLAY("M8 3L21 12L8 21Z"),
        LIVE("M8 8Q5 12 8 16M16 8Q19 12 16 16M5 4Q-1 12 5 20M19 4Q25 12 19 20M13 12A1 1 0 1 1 11 12A1 1 0 1 1 13 12");
        final Path path;
        Icon(String data) { path = PathParser.createPathFromPathData(data); }
    }

    static final class Glyph extends View {
        private final Paint pen = new Paint(Paint.ANTI_ALIAS_FLAG);
        Icon shape;
        int color;
        boolean filled;
        Glyph(Context c, Icon shape, int color) {
            super(c);
            this.shape = shape;
            this.color = color;
            pen.setStrokeWidth(2.1f);
            pen.setStrokeCap(Paint.Cap.ROUND);
            pen.setStrokeJoin(Paint.Join.ROUND);
        }
        @Override protected void onDraw(Canvas canvas) {
            float side = Math.min(dp(getContext(),23), Math.min(getWidth(), getHeight()) * 0.63f);
            canvas.translate((getWidth()-side)/2, (getHeight()-side)/2);
            canvas.scale(side/24, side/24);
            pen.setColor(color);
            pen.setStyle(filled ? Paint.Style.FILL_AND_STROKE : Paint.Style.STROKE);
            canvas.drawPath(shape.path, pen);
        }
    }

    static final class Gingham extends LinearLayout {
        private final Paint ink = new Paint(Paint.ANTI_ALIAS_FLAG);
        Gingham(Context c) {
            super(c);
            setOrientation(VERTICAL);
            setGravity(Gravity.CENTER);
            setWillNotDraw(false);
            setBackgroundColor(MILK);
        }
        @Override protected void onMeasure(int widthSpec, int heightSpec) {
            // Size the one column before measurement, without requesting
            // a second full layout from an onLayout callback.
            if (getChildCount() == 1 && MeasureSpec.getMode(widthSpec) != MeasureSpec.UNSPECIFIED) {
                int width = MeasureSpec.getSize(widthSpec) - getPaddingLeft() - getPaddingRight();
                if (width > 0) getChildAt(0).getLayoutParams().width = Math.min(width,dp(getContext(),446));
            }
            super.onMeasure(widthSpec,heightSpec);
        }
        @Override protected void onDraw(Canvas canvas) {
            float w = getWidth(), h = getHeight(), unit = dp(getContext(), 17);
            ink.setColor(0x20fa81ac);
            for (float i = 0; i < w; i += 2*unit) canvas.drawRect(i,0,i+unit,h,ink);
            for (float j = 0; j < h; j += 2*unit) canvas.drawRect(0,j,w,j+unit,ink);
            ink.setColor(MILK);
            float radius = Math.min(w / 4f, h / 4f);
            for (int i = 0; i < 5; i++) {
                float x = i * 0.8f * radius, y = h + radius * (0.31f + 0.22f * i);
                canvas.drawCircle(x,y,radius,ink);
                canvas.drawCircle(w-x,y,radius,ink);
            }
        }
    }
}
