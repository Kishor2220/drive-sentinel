# Console design system

The eight pages share a navy application shell with a charcoal-blue navigation rail. The active page has both a cyan marker and an accessible current-page label. Desktop has a collapsible rail. Narrow screens use a dismissible navigation drawer. The header shows the examiner role, session state and local connection.

Colors are defined in ui/src/index.css. Primary text uses #F1F5F9, secondary text #A4B4C8, surfaces #111E30, and the canvas #080F1C. Cyan identifies navigation and actions, green identifies affirmative status, amber flags uncertainty and red identifies failures. Each status includes text. The font stack uses local Inter, Segoe UI and system fonts.

Kit.jsx contains surface headers, badges, metrics, fetch/error/empty states, native modal dialogs and bounded timelines. Use a label for every input and an accessible name on icon buttons. Native controls supply keyboard interaction and validation. A visible focus ring and skip link support keyboard navigation. The CSS respects reduced motion.

Use two columns for paired camera feeds, investigation and editing. Both overlays and JPEGs share the native image viewBox. A narrow viewport stacks panels and keeps historical tables horizontally scrollable inside the table. Long paths, digests and commands must wrap or scroll inside their panel.

Keep expensive image decoding inside each mounted feed. Retire object URLs, stop timers and abort outstanding frame fetches on unmount. Navigation should retain one authenticated WebSocket. Timelines mount at most 80 event buttons per page. Use charts only with stored sessions or actual logged events and always show the sample scope.
