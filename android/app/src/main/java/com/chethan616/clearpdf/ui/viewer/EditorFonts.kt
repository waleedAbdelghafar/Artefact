package com.chethan616.clearpdf.ui.viewer

/**
 * A family Artefact ships, as the assets the PDF editor loads into a page before setting a
 * paragraph in it: the app's own faces, so a phone needs nothing installed. The name is the
 * family's own, so the panel reads like a document's font list.
 */
internal class EditorFont(val family: String, val regular: String, val bold: String? = null) {
    /** The asset this family is loaded from, the heavier member when [bold] is asked for. */
    fun asset(bold: Boolean): String = if (bold) this.bold ?: regular else regular
}

/**
 * Every family the app can set text in beyond the engine's three standards: Cairo (Arabic and
 * Latin), the metric-compatible stand-ins for Arial, Times New Roman and Calibri (Arimo, Tinos,
 * Carlito), and the faces the documents themselves are drawn with.
 */
internal object EditorFonts {
    val faces = listOf(
        EditorFont("Cairo", "fonts/Cairo-Regular.ttf", "fonts/Cairo-Bold.ttf"),
        EditorFont("Arimo", "fonts/Arimo-Regular.ttf", "fonts/Arimo-Bold.ttf"),
        EditorFont("Tinos", "fonts/Tinos-Regular.ttf", "fonts/Tinos-Bold.ttf"),
        EditorFont("Carlito", "fonts/Carlito-Regular.ttf", "fonts/Carlito-Bold.ttf"),
        EditorFont("Inter", "fonts/Inter-Regular.ttf"),
        EditorFont("Source Sans 3", "fonts/SourceSans3-Regular.ttf"),
        EditorFont("Source Serif 4", "fonts/SourceSerif4-Regular.ttf"),
        EditorFont("JetBrains Mono", "fonts/JetBrainsMono-Regular.ttf"),
        EditorFont("Dancing Script", "fonts/DancingScript.ttf"),
    )
}
