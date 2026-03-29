"""
browser_widget.py
A fully functional web browser dashboard widget using Chromium.
"""

from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QVBoxLayout, QWidget

# Import the Chromium-based Web Engine
from PySide6.QtWebEngineWidgets import QWebEngineView 

from dashboard import DashboardWidget


# ─────────────────────────────────────────────────────────────────────────────
#  WebBrowserWidget
# ─────────────────────────────────────────────────────────────────────────────

class WebBrowserWidget(DashboardWidget):
    WIDGET_TYPE   = "Web Browser"
    DEFAULT_SIZE  = "5x5"  # Browsers usually need more space
    ALLOWED_SIZES = [ "5x4", "5x5"]

    def __init__(self, parent: QWidget | None = None) -> None:
        # Title of the widget pane
        super().__init__("INTERNET / MAP", parent)

    def _setup_content(self, parent: QWidget) -> None:
        l = QVBoxLayout(parent)
        # Browsers usually look best stretching edge-to-edge, so 0 margins
        l.setContentsMargins(0, 0, 0, 0) 
        
        # Initialize the Chromium browser
        self._browser = QWebEngineView()
        
        # Load a default URL (You can change this to a weather map, GPS, etc.)
        self._browser.setUrl(QUrl("https://www.youtube.com")) 
        
        l.addWidget(self._browser)

    def onData(self, data: dict) -> None:
        """
        Optional: If you load a local HTML file or your own web app, 
        you can pass Python telemetry data directly into the webpage's JavaScript!
        """
        # Example of how you would send data to the webpage:
        # speed = data.get("speed", 0)
        # self._browser.page().runJavaScript(f"updateDashboardSpeed({speed});")
        pass