#!/usr/bin/env python
import sys
import os
import shutil
import glob
from PyQt6.QtCore import QUrl, QSettings, Qt
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QLineEdit, QToolBar, QTabWidget,
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton,
    QFileDialog, QToolButton, QMenu
)
from PyQt6.QtGui import QAction, QIcon, QDesktopServices
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import (
    QWebEngineProfile, QWebEnginePage, QWebEngineDownloadRequest,
    QWebEngineUrlRequestInterceptor, QWebEngineScript
)

def migrate_old_data():
    """Migrates Storage, Cache, and Settings from older browser versions."""
    old_storage = os.path.expanduser("~/.local/share/ArchMiniBrowser")
    new_storage = os.path.expanduser("~/.local/share/JenteckBrowser")
    if os.path.exists(old_storage) and not os.path.exists(new_storage):
        try: shutil.move(old_storage, new_storage)
        except: pass

    old_cache = os.path.expanduser("~/.cache/ArchMiniBrowser")
    new_cache = os.path.expanduser("~/.cache/JenteckBrowser")
    if os.path.exists(old_cache) and not os.path.exists(new_cache):
        try: shutil.move(old_cache, new_cache)
        except: pass


class AdBlockInterceptor(QWebEngineUrlRequestInterceptor):
    """Intercepts and blocks common ad, tracking, and telemetry domains."""
    def __init__(self):
        super().__init__()
        self.blocklist = [
            "doubleclick.net", "googleads", "googlesyndication", "adservice",
            "analytics.google.com", "quantserve", "scorecardresearch", "popads",
            "adbrite", "exponential.com", "zedo.com", "telemetry", "ads-twitter"
        ]

    def interceptRequest(self, info):
        url_str = info.requestUrl().toString().lower()
        if any(ad_domain in url_str for ad_domain in self.blocklist):
            info.block(True)


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Jenteck Browser Settings")
        self.resize(400, 150)
        
        self.settings = QSettings("JenteckBrowser", "Settings")
        layout = QVBoxLayout()
        
        engine_layout = QHBoxLayout()
        engine_layout.addWidget(QLabel("Default Search Engine / Homepage:"))
        self.engine_combo = QComboBox()
        self.engine_combo.addItems(["Google", "DuckDuckGo", "Custom"])
        
        saved_engine = self.settings.value("search_engine", "Google")
        self.engine_combo.setCurrentText(saved_engine)
        engine_layout.addWidget(self.engine_combo)
        layout.addLayout(engine_layout)
        
        custom_layout = QHBoxLayout()
        custom_layout.addWidget(QLabel("Custom Search URL (%s = query):"))
        self.custom_input = QLineEdit()
        self.custom_input.setText(self.settings.value("custom_search_url", "https://search.brave.com/search?q=%s"))
        custom_layout.addWidget(self.custom_input)
        layout.addLayout(custom_layout)
        
        self.custom_input.setEnabled(self.engine_combo.currentText() == "Custom")
        self.engine_combo.currentTextChanged.connect(
            lambda text: self.custom_input.setEnabled(text == "Custom")
        )
        
        btn_layout = QHBoxLayout()
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.save_settings)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(save_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)
        
        self.setLayout(layout)

    def save_settings(self):
        self.settings.setValue("search_engine", self.engine_combo.currentText())
        self.settings.setValue("custom_search_url", self.custom_input.text())
        self.accept()


class JenteckWebView(QWebEngineView):
    """Custom view subclass that intercepts javascript window.open targets to spawn a tab."""
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window

    def createWindow(self, window_type):
        return self.main_window.add_new_tab(qurl=None, title="Popup Window")


class MiniBrowser(QMainWindow):
    def __init__(self):
        super().__init__()
        self.app_settings = QSettings("JenteckBrowser", "Settings")
        self.setWindowTitle("Jenteck Browser")
        self.setWindowIcon(QIcon.fromTheme("internet-web-browser"))
        
        self.statusBar().showMessage("Ready")
        
        self.profile = QWebEngineProfile("JenteckBrowserProfile", self)
        self.profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
        
        # Modern Spoofed Linux Desktop User Agent to completely bypass Google OAuth 403 blocks
        self.profile.setHttpUserAgent("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        
        storage_path = os.path.expanduser("~/.local/share/JenteckBrowser/Storage")
        cache_path = os.path.expanduser("~/.cache/JenteckBrowser/Cache")
        self.ext_dir = os.path.expanduser("~/.local/share/JenteckBrowser/Extensions")
        
        os.makedirs(self.ext_dir, exist_ok=True)
        self.profile.setPersistentStoragePath(storage_path)
        self.profile.setCachePath(cache_path)
        
        # Load custom JavaScript extensions and web standard filters
        self.load_extensions()
        self.adblocker = AdBlockInterceptor()
        self.profile.setUrlRequestInterceptor(self.adblocker)
        self.profile.downloadRequested.connect(self.handle_download)
        
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabBarDoubleClicked.connect(self.tab_open_doubleclick)
        self.tabs.currentChanged.connect(self.current_tab_changed)
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_current_tab)
        
        self.setCentralWidget(self.tabs)
        self.showMaximized()

        # Navbar Assembly
        navbar = QToolBar()
        self.addToolBar(navbar)

        back_btn = QAction('Back', self)
        back_btn.triggered.connect(lambda: self.current_browser().back())
        navbar.addAction(back_btn)

        forward_btn = QAction('Forward', self)
        forward_btn.triggered.connect(lambda: self.current_browser().forward())
        navbar.addAction(forward_btn)

        reload_btn = QAction('Reload', self)
        reload_btn.triggered.connect(lambda: self.current_browser().reload())
        navbar.addAction(reload_btn)

        home_btn = QAction('Home', self)
        home_btn.triggered.connect(self.navigate_home)
        navbar.addAction(home_btn)

        self.url_bar = QLineEdit()
        self.url_bar.returnPressed.connect(self.navigate_to_url)
        navbar.addWidget(self.url_bar)

        # Bookmarks Toolbar Hook
        add_bookmark_btn = QAction('★ Add', self)
        add_bookmark_btn.triggered.connect(self.add_bookmark)
        navbar.addAction(add_bookmark_btn)

        self.bookmarks_button = QToolButton(self)
        self.bookmarks_button.setText("Bookmarks")
        self.bookmarks_menu = QMenu(self)
        self.bookmarks_button.setMenu(self.bookmarks_menu)
        self.bookmarks_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        navbar.addWidget(self.bookmarks_button)
        self.populate_bookmarks()

        new_tab_btn = QAction('+', self)
        new_tab_btn.triggered.connect(lambda: self.add_new_tab())
        navbar.addAction(new_tab_btn)

        # Extensions Toolbar Action
        ext_btn = QAction('🧩 Extensions', self)
        ext_btn.triggered.connect(self.open_extensions_folder)
        navbar.addAction(ext_btn)

        settings_btn = QAction('Settings', self)
        settings_btn.triggered.connect(self.open_settings)
        navbar.addAction(settings_btn)

        self.add_new_tab(QUrl(self.get_homepage_url()), "Homepage")

    def load_extensions(self):
        """Injects custom JS modules inside the Extensions directory directly into page pipelines."""
        scripts = self.profile.scripts()
        scripts.clear()
        
        loaded_count = 0
        for js_file in glob.glob(os.path.join(self.ext_dir, "*.js")):
            try:
                with open(js_file, "r", encoding="utf-8") as f:
                    source_code = f.read()
                    
                script = QWebEngineScript()
                script.setSourceCode(source_code)
                script.setName(os.path.basename(js_file))
                script.setWorldId(QWebEngineScript.ScriptWorldId.ApplicationWorld)
                script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
                script.setRunsOnSubFrames(True)
                
                scripts.insert(script)
                loaded_count += 1
            except Exception as e:
                print(f"CRITICAL: Failed to load script extension {js_file}: {e}")
                
        if loaded_count > 0:
            print(f"Engine Status: Successfully mounted {loaded_count} runtime extension(s).")

    def open_extensions_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.ext_dir))
        self.statusBar().showMessage("Drop script files (.js) in this context map and restart browser to apply hooks.", 6000)

    def handle_download(self, download):
        suggested_name = download.downloadFileName()
        default_path = os.path.join(os.path.expanduser("~"), "Downloads", suggested_name)
        filepath, _ = QFileDialog.getSaveFileName(self, "Save File As", default_path, "All Files (*.*)")
        
        if filepath:
            download.setDownloadDirectory(os.path.dirname(filepath))
            download.setDownloadFileName(os.path.basename(filepath))
            download.accept()
            self.statusBar().showMessage(f"Downloading: {os.path.basename(filepath)}...")
            download.stateChanged.connect(self.download_state_changed)
        else:
            download.cancel()

    def download_state_changed(self, state):
        if state == QWebEngineDownloadRequest.DownloadState.DownloadCompleted:
            self.statusBar().showMessage("Download Completed!", 5000)
        elif state == QWebEngineDownloadRequest.DownloadState.DownloadCancelled:
            self.statusBar().showMessage("Download Cancelled.", 5000)
        elif state == QWebEngineDownloadRequest.DownloadState.DownloadInterrupted:
            self.statusBar().showMessage("Download Failed/Interrupted.", 5000)

    def add_bookmark(self):
        cb = self.current_browser()
        if cb:
            url = cb.url().toString()
            if url and url != "about:blank":
                bookmarks = self.app_settings.value("bookmarks", [])
                if not isinstance(bookmarks, list): bookmarks = [bookmarks] if bookmarks else []
                if url not in bookmarks:
                    bookmarks.append(url)
                    self.app_settings.setValue("bookmarks", bookmarks)
                    self.populate_bookmarks()
                    self.statusBar().showMessage(f"Saved bookmark: {url[:30]}...", 3000)
                else:
                    self.statusBar().showMessage("Already bookmarked!", 3000)

    def populate_bookmarks(self):
        self.bookmarks_menu.clear()
        bookmarks = self.app_settings.value("bookmarks", [])
        if not isinstance(bookmarks, list): bookmarks = [bookmarks] if bookmarks else []
        if not bookmarks:
            empty_action = self.bookmarks_menu.addAction("No bookmarks saved")
            empty_action.setEnabled(False)
            return
        for url in bookmarks:
            display_text = url[:45] + "..." if len(url) > 45 else url
            action = self.bookmarks_menu.addAction(display_text)
            action.triggered.connect(lambda checked, u=url: self.current_browser().setUrl(QUrl(u)))

    def get_homepage_url(self):
        engine = self.app_settings.value("search_engine", "Google")
        if engine == "Google": return "https://www.google.com"
        elif engine == "DuckDuckGo": return "https://duckduckgo.com"
        elif engine == "Custom":
            custom_template = self.app_settings.value("custom_search_url", "https://search.brave.com/search?q=%s")
            return custom_template.replace("%s", "")
        return "https://www.google.com"

    def add_new_tab(self, qurl=None, title="New Tab"):
        browser = JenteckWebView(self)
        web_page = QWebEnginePage(self.profile, browser)
        browser.setPage(web_page)
        
        # Route logic dependent on standard user action vs web origin popups
        if qurl:
            browser.setUrl(qurl)
        elif qurl is None and title != "Popup Window":
            browser.setUrl(QUrl(self.get_homepage_url()))
        
        i = self.tabs.addTab(browser, title)
        self.tabs.setCurrentIndex(i)

        browser.urlChanged.connect(lambda qurl, browser=browser: self.update_urlbar(qurl, browser))
        browser.loadFinished.connect(lambda _, i=i, browser=browser: self.tabs.setTabText(i, browser.page().title()[:15]))
        
        return browser

    def tab_open_doubleclick(self, i):
        if i == -1: self.add_new_tab()

    def current_browser(self):
        return self.tabs.currentWidget()

    def current_tab_changed(self, i):
        cb = self.current_browser()
        if cb: self.url_bar.setText(cb.url().toString())

    def close_current_tab(self, i):
        if self.tabs.count() < 2: return 
        widget = self.tabs.widget(i)
        self.tabs.removeTab(i)
        widget.setPage(None)
        widget.deleteLater()

    def navigate_home(self):
        self.current_browser().setUrl(QUrl(self.get_homepage_url()))

    def navigate_to_url(self):
        text = self.url_bar.text().strip()
        if '.' in text and ' ' not in text:
            url = text if text.startswith('http') else 'https://' + text
        else:
            engine = self.app_settings.value("search_engine", "Google")
            if engine == "Google": url = f"https://www.google.com/search?q={text}"
            elif engine == "DuckDuckGo": url = f"https://duckduckgo.com/?q={text}"
            elif engine == "Custom":
                custom_template = self.app_settings.value("custom_search_url", "https://search.brave.com/search?q=%s")
                url = custom_template.replace("%s", text)
            else: url = f"https://www.google.com/search?q={text}"
        self.current_browser().setUrl(QUrl(url))

    def update_urlbar(self, q, browser=None):
        if browser == self.current_browser():
            self.url_bar.setText(q.toString())

    def open_settings(self):
        dialog = SettingsDialog(self)
        dialog.exec()

    def closeEvent(self, event):
        while self.tabs.count() > 0:
            widget = self.tabs.widget(0)
            self.tabs.removeTab(0)
            widget.setPage(None)
            widget.deleteLater()
        event.accept()

if __name__ == "__main__":
    migrate_old_data()
    app = QApplication(sys.argv)
    
    # GNOME Window Identity mapping layout structure rules
    QApplication.setApplicationName("jenteckbrowser")
    QApplication.setApplicationDisplayName("Jenteck Browser")
    app.setDesktopFileName("jenteckbrowser")
    
    window = MiniBrowser()
    app.exec()
