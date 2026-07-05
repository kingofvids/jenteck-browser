pkgname=jenteckbrowser
pkgver=1.6
pkgrel=1
pkgdesc="A lightweight Python & PyQt6 browser with custom adblocking and persistent bookmarks."
arch=('any')
url="https://github.com/kingofvids/jenteckbrowser"
license=('GPL')
depends=('python' 'python-pyqt6' 'python-pyqt6-webengine')
source=('jenteckbrowser.py' 'jenteckbrowser.desktop')
sha256sums=('SKIP' 'SKIP')

package() {
    # 1. Install the executable python script to the system binaries folder
    install -Dm755 "${srcdir}/jenteckbrowser.py" "${pkgdir}/usr/bin/jenteckbrowser"
    
    # 2. Place the desktop entry directly into the environment workspace launchers
    install -Dm644 "${srcdir}/jenteckbrowser.desktop" "${pkgdir}/usr/share/applications/jenteckbrowser.desktop"
}
