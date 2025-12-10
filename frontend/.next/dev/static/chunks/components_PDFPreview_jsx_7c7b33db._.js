(globalThis.TURBOPACK || (globalThis.TURBOPACK = [])).push([typeof document === "object" ? document.currentScript : undefined,
"[project]/components/PDFPreview.jsx [app-client] (ecmascript, next/dynamic entry, async loader)", ((__turbopack_context__) => {

__turbopack_context__.v((parentImport) => {
    return Promise.all([
  "static/chunks/node_modules__pnpm_25c5072f._.js",
  "static/chunks/components_PDFPreview_jsx_7127b5b9._.js",
  {
    "path": "static/chunks/48abe_react-pdf_dist_Page_93426c82._.css",
    "included": [
      "[project]/node_modules/.pnpm/react-pdf@10.2.0_@types+react@19.2.7_react-dom@19.2.1_react@19.2.1__react@19.2.1/node_modules/react-pdf/dist/Page/AnnotationLayer.css [app-client] (css)",
      "[project]/node_modules/.pnpm/react-pdf@10.2.0_@types+react@19.2.7_react-dom@19.2.1_react@19.2.1__react@19.2.1/node_modules/react-pdf/dist/Page/TextLayer.css [app-client] (css)"
    ],
    "moduleChunks": [
      "static/chunks/48abe_react-pdf_dist_Page_AnnotationLayer_css_bad6b30c._.single.css",
      "static/chunks/48abe_react-pdf_dist_Page_TextLayer_css_bad6b30c._.single.css"
    ]
  },
  "static/chunks/components_PDFPreview_jsx_7b9864b1._.js"
].map((chunk) => __turbopack_context__.l(chunk))).then(() => {
        return parentImport("[project]/components/PDFPreview.jsx [app-client] (ecmascript, next/dynamic entry)");
    });
});
}),
]);