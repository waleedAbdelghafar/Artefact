package com.chethan616.clearpdf.ui.notes

import android.graphics.Bitmap
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.v2.createEmptyComposeRule
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.unit.dp
import com.chethan616.clearpdf.core.MdBlock
import com.chethan616.clearpdf.core.MdKind
import com.chethan616.clearpdf.core.MdSpan
import com.chethan616.clearpdf.ui.ThemeChoice
import com.chethan616.clearpdf.ui.theme.ClearTheme
import java.io.File
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * Draws the blocks of a note whose Arabic part asks for right-to-left with `<div dir="rtl">` and
 * writes the picture to `build/screenshots/markdown-rtl.png`: the "before" of the fix, taken on
 * the base commit where a block has no direction to give.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "en-w411dp-h891dp-xhdpi")
class MarkdownRtlShotTest {
    @get:Rule val ui = createEmptyComposeRule()

    private fun block(kind: MdKind, text: String, level: UInt = 0u) = MdBlock(
        kind, level, 0u, listOf(MdSpan(text, false, false, false, false, null)),
        null, null, "", "", "", 0u, emptyList(), emptyList(), text, 0u, 0u,
    )

    private val blocks = listOf(
        block(MdKind.HEADING, "تقرير الجودة", level = 1u),
        block(MdKind.PARAGRAPH, "شركة النور للتصنيع — كذلك نرفق التقرير النهائي."),
        block(MdKind.ITEM, "بند أول"),
        block(MdKind.ITEM, "بند ثاني"),
        block(MdKind.PARAGRAPH, "Written in English, outside the block."),
    )

    @Test
    fun drawsAnRtlBlock() {
        val activity = Robolectric.buildActivity(ComponentActivity::class.java).setup().get()
        activity.setContent {
            ClearTheme(ThemeChoice.Light, cleanAppearance = false) {
                Column(Modifier.fillMaxWidth().background(Color.White).padding(20.dp)) {
                    blocks.forEach { b -> MarkdownBlock(b, null, Modifier, onTick = null, onLink = {}) }
                }
            }
        }
        ui.waitForIdle()
        val bitmap = ui.onRoot().captureToImage().asAndroidBitmap()
        val out = File(System.getenv("SCREENSHOT_DIR") ?: "build/screenshots").apply { mkdirs() }
        File(out, "markdown-rtl.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }
}
