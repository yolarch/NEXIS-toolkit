#!/usr/bin/env python3
# ============================================================
#   NEXIS - CachyOS Toolkit
#   GTK4 + libadwaita - Python
#   v9.5.1 - Recovery System fixes (install no longer freezes, safer and more complete
#            uninstall, corrected boot entries), loading screen + faster startup,
#            smooth scrolling, easier navigation, sudo password reused for Update All,
#            works on more systems (limited mode, dependency check)
#   v9.5.0 - Global search bar (searches everything, not just apps)
#           + Modern gradient search UI + Sidebar left-aligned labels
#   DEV: yolarch / yolan
#   IG:  @z7.nv
# ============================================================

import os
import sys


def _nexis_startup_check():
    """Make sure Python, PyGObject, GTK 4 and libadwaita are usable.

    If something is missing, say exactly what and how to install it on this
    distro, offer to do it, and restart. A missing dependency should never end
    in a bare Python traceback.
    """
    import shutil
    import subprocess

    problems = []
    if sys.version_info < (3, 9):
        problems.append("Python 3.9 or newer (this is Python %d.%d)" % sys.version_info[:2])
    gi_module = None
    try:
        import gi as gi_module
    except ImportError:
        problems.append("the Python GTK bindings (PyGObject, 'python-gobject')")
    if gi_module is not None:
        for namespace, version, label in (("Gtk", "4.0", "GTK 4"), ("Adw", "1", "libadwaita")):
            try:
                gi_module.require_version(namespace, version)
            except ValueError:
                problems.append(label)
        if not problems:
            try:
                from gi.repository import Gtk, Adw, GLib, Gdk  # noqa: F401
            except (ImportError, ValueError) as exc:
                problems.append(f"working GTK / libadwaita libraries ({exc})")
    if not problems:
        return

    # A virtualenv / pyenv / conda Python often lacks the system's PyGObject while the
    # system Python has it. Quietly restart with that one (once).
    if gi_module is None and not os.environ.get("NEXIS_REEXEC"):
        for candidate in ("/usr/bin/python3", "/usr/bin/python"):
            if (os.path.exists(candidate)
                    and os.path.abspath(candidate) != os.path.abspath(sys.executable)):
                try:
                    works = subprocess.run(
                        [candidate, "-c",
                         "import gi; gi.require_version('Gtk','4.0'); gi.require_version('Adw','1')"],
                        capture_output=True, timeout=20).returncode == 0
                except (OSError, subprocess.SubprocessError):
                    works = False
                if works:
                    os.environ["NEXIS_REEXEC"] = "1"
                    os.execv(candidate, [candidate] + sys.argv)

    plans = (
        ("pacman", ["pacman", "-S", "--needed"], ["python-gobject", "gtk4", "libadwaita"]),
        ("apt-get", ["apt-get", "install"], ["python3-gi", "gir1.2-gtk-4.0", "gir1.2-adw-1"]),
        ("dnf", ["dnf", "install"], ["python3-gobject", "gtk4", "libadwaita"]),
        ("zypper", ["zypper", "install"],
         ["python3-gobject", "typelib-1_0-Gtk-4_0", "typelib-1_0-Adw-1"]),
        ("apk", ["apk", "add"], ["py3-gobject3", "gtk4.0", "libadwaita"]),
        ("xbps-install", ["xbps-install", "-S"], ["python3-gobject", "gtk4", "libadwaita"]),
    )
    plan = next(((cmd, pkgs) for binary, cmd, pkgs in plans if shutil.which(binary)), None)
    python_too_old = sys.version_info < (3, 9)
    prefix = [] if (hasattr(os, "geteuid") and os.geteuid() == 0) else ["sudo"]
    install_line = (" ".join(prefix + plan[0] + plan[1])
                    if plan and not python_too_old else None)

    lines = ["NEXIS can't start yet. This computer is missing:", ""]
    lines += [f"  - {item}" for item in problems]
    lines.append("")
    if install_line:
        lines += ["Install them with:", f"  {install_line}", ""]
    elif python_too_old:
        lines += ["Install a newer Python from your distribution, then run NEXIS again.", ""]
    else:
        lines += ["Install GTK 4, libadwaita and the Python GTK bindings (PyGObject) "
                  "with your package manager, then run NEXIS again.", ""]
    if sys.prefix != getattr(sys, "base_prefix", sys.prefix):
        lines += ["Note: you are inside a Python virtual environment. Leave it, or create it "
                  "with --system-site-packages, so it can see the system's GTK bindings.", ""]
    message = "\n".join(lines)

    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    if interactive and install_line and not os.environ.get("NEXIS_RETRIED"):
        print("\n" + message)
        try:
            answer = input("Install them now? [Y/n] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = "n"
        if answer in ("", "y", "yes"):
            result = subprocess.run(prefix + plan[0] + plan[1])
            if result.returncode == 0:
                print("\nInstalled. Starting NEXIS...\n")
                os.environ["NEXIS_RETRIED"] = "1"      # only retry once; never loop
                os.execv(sys.executable, [sys.executable] + sys.argv)
            print("\nThe installation did not finish. Fix the error above, or run the "
                  "command shown, then start NEXIS again.")
        sys.exit(1)

    # No terminal (started from a menu/launcher): show a window if any tool exists,
    # and always leave a readable note on disk and on stderr.
    print(message, file=sys.stderr)
    try:
        note_dir = os.path.expanduser("~/.cache")
        os.makedirs(note_dir, exist_ok=True)
        with open(os.path.join(note_dir, "nexis-startup-error.txt"), "w", encoding="utf-8") as handle:
            handle.write(message)
    except OSError:
        pass
    for tool in (["zenity", "--error", "--no-markup", "--title=NEXIS", "--text", message],
                 ["kdialog", "--error", message, "--title", "NEXIS"],
                 ["xmessage", "-center", message]):
        if shutil.which(tool[0]):
            try:
                subprocess.run(tool, timeout=600)
            except (OSError, subprocess.SubprocessError):
                pass
            break
    sys.exit(1)


_nexis_startup_check()

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib, Gdk
import subprocess, threading, shutil, os, pty, fcntl, select, termios, struct, socket, re, io, zipfile, stat, fnmatch, signal, json
import base64 as _b64
import shlex
import time
from pathlib import Path

NEXIS_APP_VERSION = "9.5.1"
NEXIS_CORE_VERSION = "0.1.0"
NEXIS_SCHEMA_VERSION = "1.0"
NEXIS_RECOVERY_PAYLOAD_VERSION = 1


def _validate_recovery_local_core_destination(path):
    """Reject non-directory or symlink staging destinations before replacement."""
    try:
        path_stat = os.lstat(path)
    except FileNotFoundError:
        return
    if not stat.S_ISDIR(path_stat.st_mode):
        raise ValueError(
            f"Refusing to replace existing Local Core path that is not a real directory: {path}")

# ── Embedded nexis-core zip — decoded at module level so it is
# ── available immediately when the app starts (before app.run())
_NEXIS_CORE_ZIP_B64 = (
    'UEsDBBQAAAAIACMhhl3NURy90QsAANAbAAAUAAAAbmV4aXMtY29yZS9SRUFETUUubWR9WV2z27YRfdevwIwf3M5IVJ00fbCfXH/l'
    '1ont8XXSTjsdEyJBERZJMAAoWf31PbsLkNSN2wePrilisZ9nz64eqXfmqw3qhfNms1n+VviMrVHhGqLpdyHqaLaqtvo4uGDDVo2d'
    'HgY7HLfKm1Fbv1Vh0GNoXdwqPdSqcn2Pz11nB6PMcKSPKZhaHa4sWK568+mt0uPY2UpH6wY+aWNQH03lzsZfcfJsvRt6M8RCfcK5'
    'N7/c8VuspMa/gOs9tHvKYtfCTH8wNZmBi0ZdnfQR3wel1T/vPuDBtXO63qpLazuzXFjpQflpYGF2gN1dB6Xz8dp6U8XuWmw2jx6p'
    '575qbcSDiZxH2g3O97pTeqptxKHYwo9PN5snhSoHMrhgRxaVg9Qqfub//eGPJd0YVHrqfGALvYHcgfQ9687WeLNWJbvtno6Vqne1'
    '6YrNd7PwqjXVyfjihXyWFAQ4xwTV2TM8RcfUxUIrLV9Fe4DtOXDK+aS5+TpCEfZiKNRdhC6V8zW50Ueruy1cw0pJrO2wknbQwVDQ'
    'g0JUWuPhSbg0eoPvh6PqbQj0mYylOME0TYGRXBM1i833s1lz1hUv5S8xbUC8kCrmbGszVGZ3QIzgoto2jfH0JECx6FRjhxo3BrE8'
    'GByz8bolCY0cRQ7bcBJbtArT8WgCeVuzfsXmz7MqnPXw8Af5LMlTOBVUbUYzkDBrJHpwl6FAnrXtNPlFygTWmTEUmx9mkfK8ePXV'
    'VBNiX6rR+AZpBGd703T22EbFgUXR5UR4eB9FjI6TN6PtyaAUsDBVcETYN1ADWboPJzuOMI2dHHKpDgjNxP7KcqO6OH9CcRgqMd0g'
    'IH9Zq+x8hBs+pj9KRRprRCOar5GF/u3+/bvdKi3kDMeai+cRKjhnwGbzYkl9rkPVm6glLwYKaYjeHti+vV4VHUAHZ7iu8VoDow64'
    'KId/uxTwHgVGaKVQFoPpKH1ho/NIg4NzkZAAl+ZUYmn43lsSgnjs5mM2et03cHkIrrJSIeLFD7oC4M1I8dtEaCK5vDJVpUDATu0Z'
    'bqI5Op+zhgBtQCUGYNIAnMlpbmrJ5dboLrZXqtRcSKlqkBqIYKHup5FjUquHRqFKu6nGRT/ZHvW5VW8+/vJX0V1k1DvyxTMuZ3o3'
    'EGg01vcXqLXncjlOPmFrlupNr+FmNQ2nwV2GFNv7BClhsynz3z/rAY5BrlDMoAbsChCVk3GGoZs8n7Hp7qV4KCfGlroJMMZQasC1'
    'rCryDNFiz8xxuaDaDXUB76YjIV/QvdkJkCMBkLE9HKbxF59nkGhgfLsP16FKSIy6r4w0oY8m4pN8gPoEFJ0NVaqjjDR1rvIFBOk8'
    'e2Z3dK7mbFsslZZWm0ZPXUTAUuNCv4JxXoAxZfiz2xYVTEQzePWPu/vP9++ef7j/8f2nzy/vPpYKSYKroQz3Udw7i02h+Sgakl5Z'
    '4maTH3KO8u1IxeNEFuMPr6+3aB5a03WKPA9cFSNMwq+EVUnU73FxATVvfpsQBbojqINpHDfzIVgOJsFPsdg8ouAgAXCL9o4OFaGe'
    'ibkupQnl2pxzE76gNp5iIiQE6Q0UcpBFdWaHhm0ySaBqvOv5/99iII+DusWRQj3vDygKN4UkAEmHVj7X4Bqs+KulH1C7mkY8hM9S'
    '8ayxSGqCQn1AAE8wMbu0oeLXwwSe4WGquRTCPZgREZZzPSajiYMEPrIolSBqm4zYLq4TNFxBghC/nBcUaeTm7D2kPSKFjKAjK7Y0'
    '+872BIUXi2QhwU+5u3JDaqZO6i2dWuifJmCwjV3LEa1WZC/1r1WCrOVs1avXdyw+gSNytu6YrMLOISRHkl/5IbxpGwBJQgy6bUfw'
    'f4UXj9R7knbsX7RVOzAZu2GyK+K5f6gUwgl6c6Ga0UKvUy2+fflKgUqEXoPMIQiOCgqQOZMNfPP5omPVlgQKerG/c8Nxl5OR38Al'
    'aBFUbDXHW2dUVwRStjJM5FbVidDR/SgrRktBvrJzqBJQ3JJ9Re8mBbnm92//bgn4HMVQAJD5E4x0l0BR8XEa95XXoVVHnGdAtq6G'
    'axMQg3ryt732yD+kPmV7SQ16z2bv6ebWwN3hFGYbCNZI+MrjSa/Z2WszlwKPQMMmVwPcQg0jy0EzPEU3ZhcIqX8hg4si+N5s7iSC'
    '/PpcN6weYaQECjQHmbHbwUFjWWQBITdc8P+dKtnxJedXyQmWHjSZdIMU4rXEdU36YiGvwp/4HSKhAvStu+AdhGN0YWk+9D2/KP8X'
    'UTLPgKul0Kd3G8SN350bbdQngxAsDzpUQCmVsTzE5IE+iK4s0ufnPTd57pRJVcRo51OMFlUo8yQP8neLKkhBNo1tBPeDEKm0jmo+'
    'CtDhJcSrHK+xRWnuepVGoM7mSLCM8GCQe/HTnXJjQrPU9RxSVJgc4y3GKttc100hoQjTD33NjUvpGjxK4AFWjd6egTgYHZ4lXJak'
    '6fSQWTZxKZ2oA5jx0vYSA0egJQdfPuyaa3SjdPogZn9fPHlCST2YC9g4P681RFXqu5vH9xglx+hcJ9LA6qlp4uLDZLv6pknT63M3'
    'YYoldz3m6h5q7ak0DkKYuK0cEhxsV4i7Zf4vSUMuzwAMfiq+rHKRoB+0hIrlyPyZM49fEQwqqQD6gRKw7MKhO9Ef/Yk6VjVaVy6I'
    'nfpmspJ4tDGEhW4AjU5QjUJF/Y+Oa2o9bzMwrCkQ4vCaC5DYUwcPnU3nRuZDKRYLVWBXBTf5Ki8IwCtR9WVZgge2myVHRzvOxwv6'
    'frN5z8n44Ipb1kSpNtMGQelvi3xc/AtS/v24lCxaRgHxaBCeYPux4wqVVEy8hZcZGA2G6atETVft9f39NqEY+UsmnB1x2/qb/CjM'
    'k47zmTgzGzatPls8E7vg7of7FY5aYh83g8Y6qVD/VzfF7e85/ryeAWEm9Qr1nskq2bRDVgDwbqfIwIXMIy4ezGMXgS3II6gVjV6Y'
    'u5iHFOqdU1WnbU9NuEeaceYPbtix024Ei+vfMp3rMGilLcomlVXahPGWSSbizP0IQmS7shDYCzWaPIHdjqrzdJpMhwjMU60dmVD2'
    'bkIazRySbDvgchqQAect2XQXhS9I+sFefXYWsTlORgZLTYadFpYoN7N4NM5IJIib5m4evDnYRBCliQGH9kJUn6WWPbfleb71hmmB'
    'iCBZCZM5ucgum0eJXRhNhXhUIN25Ld7AceLE3OTOaURjB2peYKDLRtfr1ZD2bcdAh/8/IHO2UNc6DvY/pt5yBqWwpMd5iiPxRHkP'
    '8EWcouRNZOcd02gSMPmtxnhL6qKgIpnSowYpW3AoVUxqSC1QmFKClKVOOvfQ5IvwDbTLTCqRxb1/wJuo2R7WNSlLEAKd/011SYEf'
    'kzJzgOZ6Zx6+f/38kwTFT4x1s7bJtctAwN51jTKi1wxft6uHHG9iBi4wKK4wgkT++nN28jNSO5i5wFeBJpvm4iEeSlMlDQEgs24Q'
    'hq4+0QOBTd4mU0NJm2eE5rxaqtjgOk6u3CV3uUuWJJokl0k+JcHce6jopdxo0XUddA8HprE2q7faVqVHO1kv5WXSVqXV77x4mPe7'
    'tuNl50zQVti5DzgFBu3NF1lO7UFk6PrVviMt+o1fetJVlp6B0TnP1nn6X72VV47rpWIiOgnaZQchK8T1Qphwawr7DIOFek2tFpBp'
    'vtJMEnMQHvZcms6/2XdzBChnZL+4CxIMacKfOEkkOj1N2zdm5ck0h2PmLvRw4oN5hZRVISJFeI8njhOPflIg1PTTmn5DxJGmdRlH'
    'WkBmIT8qnA1P7vt4Hc2+nqTezD4AcPJyLEFMlFV1KtD1zx/UXwLNlFdwt5Le+8wc+TONK8UIMh4mS7/qIP2o/Nc5ntM7QWTaKgCa'
    '2Iso0bxcQj+GN+kHlfQOEU6qnF9lu3ebh3m03d88Lb4Eh4Emr6wFupYxe2XTluO+ymbJ4O3NNiv/tJMXjLQUvX1fPSn+NC8uZ5h5'
    'Nrfi9FY+nwD/i2z46omGdAb8m51Y+q2l5kbONVPP0c3tjlvXRMugfEeFo0ez4DYnedpx9faYIC+NCfyD3IyKST3ukPVZI4ZoXv8F'
    'UEsDBBQAAAAIAKoehl0I9BvtuQMAAOkQAAAlAAAAbmV4aXMtY29yZS9leGFtcGxlcy9zYW1wbGVfc3RhdGUuanNvbtWXTW/jNhCG'
    '7/kVgs6RVl+WpQB7aHcvBQr00O6lxUKgqJFNWKJUkoptBPnvJWl9W05tZ7fFGkEAcUi98wyHM9TLg2GYJQiUIYHMJ+NFPssRjrdQ'
    'ouQZGCcVleOmazvm48lI4UD42ObYIytmgARkCRLK5DleaDmR5YR/OM6T/vuzm7mtuKCoBDXvWBWIWjXubBnhgpG0Ea3EJ4S3x99+'
    'N34ltDl0kxDDWyIAi4bplxyiMAmDzlrKJYRCQjJlQyl2PT+DPFiFppzwqmaZXFQMbWAAZ1Ul+if53DTtcjf1sJ8FliN/s3/tz22F'
    '5aoaMXHDSm9YmXNxrDVMKljOB0NZNVTUFaE6rB9mBlBSgjXQD8tdyCpaHOV4jgoOevy1DU16P6W/SEmbolhggIMILiJoJ96FATlZ'
    'ovjJ/dmzPvmfg1tcfc7R3Jupqx+U2rvcVbmVDAt7v+FQyxzWY6Z626CCG8bg5MPUwEEePyKUjjxwRBCMitGyiuYkA4oVmWPH8eAf'
    '4Tu1pqj25sjpGhGWINwdNu1joo/COcAIcZFAcy8izCzfl4HBQJGw/RREbjtKk2dUkP92I1ZnECVkpCnf5NAD2uMWoq9eO2AUilHx'
    'aigldHMBaZL4I6DQdj3bsbCqsBW/Fy26eX8IlUxFkbQUkw1qbRfPyY/EgsuskH1IT5TJ+PHLl18+f7ymnxhsb/zdEBAGrwvEt0Pb'
    'mtRv6RzKgF1K5JoBV9FZCteZ7bY4re9J5y5UiqH1fFrUqWz8wJPOtx8Cq6nl/QkuMp3Gkq7XbFiTdreU9NQUMm1oVI/pd5lQIhgq'
    '5S2g3+r/Lyi319+0IUWWDBDTQ7EFvOMypredb/BTBweBF0c5drEbxChP8wBHcRzmaewF3hpB4EIQBnEa+wFGQbyKYzddRysvjVar'
    'Zfo9YrpuXoR3vi18jcR2uFf0k6xCXW674mWTcjPkQo3wTl5UR6mQpfL1QmpeSobWuhTGuem9qXBtF5MUJaJJls6SoZN8Mv5qX/Fi'
    'dl8Gk6CYj0b3M0cfIKeyb7eTLHkT15KV5ulXTrqKauOvj2+rWVtQ51av/S5q/MgFlNmI6pzNW4X2WosM5l6tkh8+2nCNWqp6yFxq'
    'prayJZo/0btT7bTX53pjtbUMo2OF34Ct3KljhGtSTRXHan5se5Y3sd+pdirgb0fSe/Jknlj+OGXvU5NNQRWKcsMus7nRROkdahTE'
    'vmI7uXey3owUJ2p2ENmus5gl8puPIT1+ZU7Cv0XSn23atWxa7KsqoQ+vD/8AUEsDBBQAAAAIAHsghl2FsdqhegAAAI8AAAAcAAAA'
    'bmV4aXMtY29yZS9uZXhpcy9fX2luaXRfXy5weVXMPQrCQBCG4X5P8TG9uYGVpLBJIILtEsNEBrM7YXYIbuchPKEn8aezfl8eIsp8'
    'l7Kb1BivxxOlFueE4qMzOF8lM2Y1dN8NxpNubBWuutzEGyIKYTZN+DnNpGkdXS6yiFdIWtUch35o47kdTse+CyHGj1BEc4zY/7c3'
    'UEsDBBQAAAAIAKoehl0zFetFhBEAAIRIAAAbAAAAbmV4aXMtY29yZS9uZXhpcy9jaGVja2VyLnB51Rxdb9zG8f1+xZqCEF5zZhCg'
    'CAoF10Zx7FaIIzmWkzRQVYJ33DvR4pHXXVLyRRUQ5KFPfciDUeRH9Cf01/iXdGb2g7tHHnUnx0BMGD6SuzM73zu7s1QQBIOCv8pk'
    'NL3g00suBm9e/7jNv8Gzi0Ry9jF78+Nr9jy5ZtNysUxEJsuC8WKeFTwaDDTOaLliacklOzl+zKqLrJizsshXBwPGHhEUZwnLsyvO'
    'jpGU0yqp4M08yQpZQYsskqW8KCunFSCTImWCV7UoCBh6ljMmgJA0m8244MWUSyDhqFJDH5+8YCmfZiln2Qwgml4sk/C8FOUk54vI'
    'A0ikzOYFk/yKi6xasVIAm8UMkAAcdZXZYpmvgJBlKSp5wILqgoNYquuSXSV5DXjUQAGQwiwn0UsQEzyr683rn5r7//xvgG/+vaUa'
    '3rz+mfr/xJgjbHp+86+f2fcn37DD54/ZXx4/f0z9Xneh+G/Xy18sTYTuKUj4DPT8BbBz7jTtTG+L8DRL5kUpwQSBctbQnhUVF0tQ'
    'sWTXF0kFhsNJmJIteFJs5qb/3y+DAEx+MBPlgsXxrAYD4nHMQI2gQDCqogT7yspC6j5pUiXTHAwBVKk72VcjNst4nqqOvKgXpsdj'
    'uB/oe8FVe7VaouHrtydLHCTJ9SjKBfNyPufCdJnzKlZv3D4S1LxITB/lPglY7sjxjhF7lkwvkzn/uuZipRxmAKjY2EEaxnGRLID3'
    '4WAw2GNKPuTJjmsgq4x4ZbuL+p3/Gww+s7oYKCq1hR6QhaKm8fcQ3LSY55yVE8nFFU9dFie8uua8aKIMBhYKRhIFFxGG47IxRzIP'
    'Cnsva6nMcpZMKxl5Y0o+xX4Hyk1kJZhz7TEezSMWgLsWPA9GLJBVKUBheDspy0rhIOs6MEAbcIi6KIA7hJwBxZMY4k6WKgT81RLI'
    '4BqHsbkzwHSOCChCMTIuwz2BTWsBsqn0yH1gjZwIEMJgkok40az7kHtsmgiRgfTViMqQUY4ziKvLHHwPjL+WfEC4PoOIvOSiWtFT'
    'ymdWaVUoeT4bsod/ZCCr/MBGIz0dYGtkWGcPxuqFZmpg0cUxkBXHDTJ4bOEKm1CHCgnObgiZ1u5tpB5JUbfnLFjrbYgY33g0PRC3'
    'ra6aPN1TP0HHph/6qTLyz2HmzWGGJe+vskmWw+QUAvkjijxDxcW3h0+PvgCXD+hG4Tk6tm/1rXr/7PD5i6PDp/he35r+j06+enb4'
    '4ujzp48VUPMMUbTtf4a0b9EIyVMUMWQjB92Ua9NJYE6EGRSncmUwY+UAISgrqfMqRi8rxWqMPVAYpMQUHkQ2qXGo+JKvQrLOA1Sm'
    'USr7J/hvwRUhFX9VAWbqFSHoMhxC4L2GgDikDpAdwByg+oFd0m9WsJugLi6L8rpARys+SugHsAa3LZvBwZT/JgtgECaOsWNHYTBN'
    'pherUiIGczscwXtepDy5KmuBLfaBWh3oRVK8TESJfcwtQc8TUadElr7zoBIxvQDRFvUr7IFPCmrGUwg8FDzUnQdVT+qiqrFV3xFM'
    'yidZQnLQdx4MDcIWEC6xBz09pCeCBZcuJPg4ttl7D35ZLh/ESjpw+9AIB+7Z2tuB8gqSNGiq4DzFeZCkvkKdGfk3GkLlUjdsRtUe'
    'eG6oFagwUMseO0UbgZacY74L7jXhQjJZwjwB9pFmRSIgu3WskEGyKPG3XqaYyGI2qXGhYS2SS06wMHGI6wxwLpJqSknxRHsHEDfV'
    'DpLrCagoxQJc6gcIaGMgJpL1JBTB39IPwz8dnEXncDP8HQqHwX/I17AH6uzvycMfzj803ZtOHUDQI3pZZkXYvI3kErw2HA4Hjsgc'
    'IFAFeYB2ULS1rIK4h4nWb8xB9fNNkCzST34fQPr+6g+fxHAHsK/WXyTIiXqZiAXc3EaQTYU4vpG5ZpmCXQzro3ha5rmaKuI5TLCh'
    'DoNNqrY2i+l5hSKGSj90YjDS2YjKGMwTpgrmPiuySiSLmTQvlioHlFZqSQGThBogcgibJVmu1NbRyIWABlghochRbuRquiOK3VA8'
    'bEn5hai5GdolHii9grkNIrkSVEt5kNFWWUJpUV0ILsscUjb1lFwBsZjuUohE2jrU2x7YymbrsbfBitIHy0xSLmLI7glZiDIiUhXK'
    'frGgRmKtp5gsPtRPwxZl/8BcXisruHXDFqVPCow04mk/msLKNZsmeQ8l+vlJkkvrtldqAuexCUoh5noH3irDJI3uW+3LZNftZMDz'
    'dBSkSbrBwpqGblftyA/Ozm30B6uwfkGKwJnoCu0Ef2gKMYMFDeVDRyoLSO1pvUOrpKSqhHJBnGh1E0ASc+58YsE0C+hIBXGE2xcJ'
    'LDFC00Uv3mI9QYxUDNT9N3QyIbBzomoLOOzMsCKd7I08JJuvs1lwQwK9bdiDcAZ0MrILk7xrGoPz4cBoFKUdbeCFcnGzBbKhj2sB'
    'pPEoWUKekIL6vDHtxspw3WR2EEqTzI7McJoTZEPlliXYQzvL9Nl0mxU9yGYffFsMbRxamgYNrktdtGadap61cPXjZjl6uYpNUT1p'
    'ElpKGccdE7jPu9vs8L4Rus15G4PhnJBYvu1T02Z4xofNHLsDdHG6SDD/4kCuz5p+H2ep8cKGvwamzdAGOMOVAbWMuS+8HoY9/byZ'
    'QwOAO5MVxPt1NmFoE0DfibsA/hCDmGuPOq65JqtfNfpz++ALLz5BY08qRWH9jj5dYb4lOhPgaHPXwDMT0lUqnvOKv0Wk0WtqR2r3'
    'waJCOEx6NtHckDq4exlBEDw3u+RTu1to8wW1l4O78ez6gkNGV0lGmQbyXolaVtelqC5Wkd3Xogl2bBBEKi1ptoBMdsTG4/YuJNjQ'
    '6YvDp08ff4HSbtbEPRDfHH95fPLdMfmGGZMm1hyTViASsxivVU8QanXYMve1XkiHn1ptwcVXR6enR8d/buEOFpnEncZtcNzJF2Vj'
    'zRB77CRPbayRuE+Wqj6U/mCFYgW+VPzAwc8A4QKWmJCUwfIALDivYZ06d3ChdWNix5BpjIoRyJHTJjv8l/N5MsWihqzzisG8r9PQ'
    'qMWwyU+3YPjrbx4//z5+cngE2m9Lrq2C1hDOLvUjVer4Le5J33cnW22facb87WtdI5OmSCY31ceakpi0lTAZqQh9hKtmL99eivIK'
    '5ot0RFvYunrERF1g0IM1LtgMZKVlygOdrlemzKX25bAswwU3u8U6lDhZsHUH3OQlFFi4oSJIxaZgn1Pc+GDl5Cora2kqcBJtuWDX'
    'WXVR1sieWYA0++vOFi6u7PQersr0N61Q7F5004wrCErnG3OkzVcSMl4qH/AbrQTH/p657RCT1PU6xRTMmrWK7WfYMistDEbjTesu'
    'Z8XicK/iOQ89xCPnSe/D486wfUu6o9LPWgPNys0U4eDB2blpGNMSV4VXnGr8dZsxWsdwGdpDU6lSFDSx5MhZBqJuKjmyhQucssDw'
    'vRKF2Rz3MDi23Q1NmZ1tCPViQm8tD6NO+vUC1eHd3QnxV2R77NQwgT5z0BAxVuXLa4ijgk9LkWJ8L8jpWhaElwO4NrqtYdiu3hSh'
    'yDi0fuvRoBh+CAyDTaVNC3ntpvHXTMLKb2ABjPO3+3r1FjJZcATop13CL6xoUx3rX3+dSvYybux21Enu2Nz4zaauon/9Rq9eNV7n'
    'wGttAIcD10CQq8hWpnxl5OU8SvmknofBF0dPnjC2jxvY2HnYo0IH6uRLfLEvo33cEdzHwoCRkOPHI8OkQ5kTikymq8a10QMCfVP6'
    '8oKV58zPa8gc89w53iHdoxcq79CQLLSC0Jn9MHL9yYt0m4Kg7Q0ZTuxGWy/6ujuSSI6DenNT1Oz5eRLvTbd7M/pmHw61lhWzMgxM'
    'cgKDiQpnuxCdcbwvh1ToNZtQaDwei2gJetoNvB2mq7VaWntIQ6PbFcyGzG2d/Yg8fsNO0Cxg4c0Hn7IP1Ka/A2tWLrfDwKfJtGj6'
    'fdL7lYYPrgja7F0nAhOGMDiaF6VAYYInGKP51DPK6wysFLAxlbioaKCOcgSb9726peNzqDnLClVZd72sbZddSlXlEANks9hTtbX/'
    'nmWxDh9Pjv4KuTzyjJOZzk0VT3olDVFAJBkuVWizQ+1Mr9iM57mDZwKLBVZRRY0vltXKSOYr8Js8HI5Yu1oBpiR51WxhK0To/RUd'
    'KdCpEZoYldZwjQR30pYuRIL1N1zvFBSR/fURLYMULTOIfkRgk3CDxedNzhJeX2SQxi4FpzxWFw4VHshp03qK7CMetCIbIQOI4EWq'
    'zsLpMEohfYSHVaboIA4eRcozDChIPQnmA1iX1Vn60Uxi8eEjXk0jiNSLEkgsEJ+qKzpIMA2hBjf1YDC91cDiyiYnTjJkPJiSJ63a'
    '7tJRSLNCy81C2Q/W2dyqOQ2HPZHh9DJb0smqxvTsQUS0BDJLwGeLq84mj15v9s3GaiI1mbZ7TkeUZRUvyrqosDrVs7PeFqEL2gvZ'
    'CUFqaSKLE4+2IBhsN8XtnvtQbGB3INmA3Jdm90jTbhQ7kNvR6wBsptYG7y+plvmexW43fHu+rSuzO7p2H1RX6z0dWyF6t37dnMSz'
    '5+m2sjbNpAbqNzS/b79H4IZ6a5RfuXDeSSxV91vj6n3JyC73xt4Qa2rcrEqL6WGPUi2bSIk5aYCbkM14/gowJ1FShvHOzxi8HX/O'
    'CR/D46Yag+Js3Wyt9XWZrh2d1omblHhXEVi2ILYIh59DsH//gmFfSKTTHTsGxM0w7bZ7BkNE85ah0PGWHY+w7EaWJQd3UIBCNY5y'
    'ZY16+wBNp6LxQCEh2TI6O+z1h2an406ZiqEKfFlkXMawCJCY2+9A3hroFnSuQWzhnUfm/NN746LdPtmc49rRMe8A3NDhni5qcf0K'
    'ftrB+vrUpuZi5VBvRZ6esrypyZ0Od/BWOwbNtTs5RcPoVh7R6n5nXtU5VFJd3DnRekxRvUzWi16uNnFmgO+eitswLf5cALMJEWcL'
    'PPyHx0hvsoov9JQeE58M39COCN3gkcEu8+rOD9dkqQi5ufXJINwLcx6xz4bbQjcs4BkDnxs6bku3LjvDFgangBEaFLS7B0iBZjsA'
    'kt7LI82EDpvWkoftQZ0a0dgpdoWdA7RrFrZOofhT1Habh1+0oA8C6iSPeTIN7tIYXsCOGgMAKAvQItWlMIhP22DpwLuuGAxMrSxU'
    'ZfQ8Vaq7WwX6Mkzi/KczgJ14Ncw5/GqDwOgpuP4Y7KF3nmGLCyedHnTeeZAtL4dEM9HrWjgVu0V7ftuCSDqQSjg1SbElUg6HO+hB'
    '8Emd5WncxMIt9dCysnsZzDaDmcqCtfJtgXxN0orRKBADfilEvaw2LJu7rndgHEQnfi4QbtTmzugcWb29vfkIm6W1Z2/bYGwmuHYU'
    'bCPomalneoF8cNMyuNtg5MTtrsRZH2N6f/Lmjalz8z3AbplzP1x3+z3zZoPq3e70mVHo+7UJ2HgFM+mWuall1gL2J6ft/v3Z6R57'
    'pL/WsMI4UCezGMSxCzpIg0Wjqyylmo0vVDy+sLycY+Z0s4zUCZ+l+jrEz8Na34b4MY1OnfQh6kDgJYM+UwR3OddHFQyViMhSHGEi'
    'Ktc/csCrOV+ydtjVwLZjAVBioPq/oWmPRmLss03XNJGvfUkWqk7M6p1GScc87oxxjUjs6Y2ubtOyqLKi5oN2zNNqMueESJCYIhvM'
    'naKxUOvF+DX5mn5DFc7vIUgnDd+Eu526d2544rXHvoNZCc95OaeSbUgY6aq/OchMtV2ngupjaj69xL/rMcNP0pUGOZaA8kxeQBAy'
    'Gk8mUv21jzt4tDbXmN+DsXMG0hwiMFu0bYX2HZAylzko5YSxzn76zFQAUj64MQZxu6HzHUeozNV7lMpc/uoE0h3NsTGBwBXQuCWg'
    '5myhe3Vact/JK3NtcwLLXP1Hpgw2/4xPit6DEWA/NYdi1UFaWNHtu39mQkK4qIvOGmbO1UEsPXZHvsNg2R9+TAEntZFc9SZBNFIY'
    'OtS6fw1BdW4OfzmEbXUITKEi76K/d6FYpVMSCpV3zkuPfJZuQ/L54P9QSwMEFAAAAAgABiGGXTx528TCFQAAU0gAABcAAABuZXhp'
    'cy1jb3JlL25leGlzL2NsaS5wed0823IbR3bv+Irecak4iABQ0tbmgq1JSitSEUu2pYj0OlsyCzXENIAxBzPwXEihGFb5I/yUpzzl'
    'w/wlObfu6Z4ZkLKzqcShXSQw03369Lmf06cVBMEo15/SarbM0tHPP/146P/R+01cafV79fOPP6lXxXYb58k0S3Ot0rzW5Spe6tlo'
    'dJHqStXFWtcbXao4y9QOp1U4qFCxqtJ8nWml87rcq10BT2GSQKvmI6UIl+myKLVabvTyWnk/uPayyDK9rFWW3mhV1XGt1VMVN0la'
    'qzAvVJXHu2pT1ABJJzoZ+zCTNF7nBeyjA5OWeqpWDWAsY9JKlXpXlLUPYZfFuepjZQE/VbD6LU6N05JHI1r6k142dVrkHYRk3APg'
    'CMRTAaBVGFfXFRAhX6XlNh6AaAlQx9e6hVjFQK5lU5ZAeyFbXAFHgPJNnNlZB2BlaVW3sOgbMheBJnZUdWByojMNy52d8Nb4W9y+'
    'v9ojzcoaRvgQsmLN1PSJsytBbtQurjcgaiqDrQA6MHY0OtFVus5V2WSapGlq6Pvyy29f/uVcEe1WRenRT13pFa4mLMrXNPH0RoOI'
    'Llk0ETrKdSsbM8QNADF8/MazPoEYLotEq2cqUhsdZ/Vmr45V1SyXuqom6jk8Tquq0YhHkycT9QKe6LIsylEAujhalcVWLRarpm5K'
    'vViodIsyqOI8L2pCtxqNzLNyvYvLSpvv1b6yH5urXVngkgwQiZWlVwbae/gqS4nyowKAxsr7V/zVHdFqhYw5ERH1RgEd1i0YMAML'
    'fjJBCi6S1BuMkp23o9/zV3eEcE8GnBKDiu4IeNUC+SDf3TEV7G4bmxF/Kor6K+DQRJ1r4HFa772xRihl9Ll8/yrO43UHLCmRjBOr'
    'tKCHoxFKR+TsP1ws8ngL/ByPRqMvFJtU9UZnO11W6gGz+9v6fzRK9EotRLtCEMHtrp6DuSnHavqP6qooMlRLpUDUX1bXCryEakCE'
    'SCf1p12WLkF/9ro6BpPp6ugMdQMngt9gCPgT59UtTAaNyndNHa6C7/I7XvNefWQol3MVjIFVZboLxyCeMD4cWwClBi3LDZwUTHUA'
    '04KJCvYBj9KflnoHnuX03etTVNKJeqv3V0VcJmfo9spmV49bhMgy9eG/jjPQUiFO2eQLq0yhkbdFmhCd1L+prwtwqhH9GVtqnW/i'
    'UpMdSpdz6wNJ2iZopcAQgE1dx2kOttAAnVg/Yum3ZTlWsEBHtAVtqwCMwYgepivlImr353GjM1tWAprHibvNsTcBNjRL81URBt9g'
    'bGABzNUT5MPgPOHJ6zTTXxf1azSjxBsfFebFKlB2o+rozoF3f6TApLIVnsFSKwAXgQkFYUmAsT6a+ByUvg5fiFgAQ9vlvlAX4CvE'
    'EVkSxGCrUHqX4Cn3duwBCi14tiM7Ds3nD5Ksuy77N5SItCrywKGbh7QP6uvCBQAkIU8LsprjEqAZHGFtwXACxFFLYKDvK5ZGwsUG'
    'ZT//+J+yND2LfAsZCgzjd+C9+JwQh7eMZxBJulpV+CEyM2aAWmheiiOCt9YphTRlwrhECJMHs78gSHaewBo5GstISPznWGwTqv4/'
    'MdlskpbbZAGmuV4QbUMIKyoy18Bea3/Qa07rdKtZEOZqFaeZKvJsz/IGfhQFHehdlCDUx8CiXGfHKNpoWSnisUZIJOe73In1UNxw'
    'EXCKGDSxOHxnxHdhmAF861hQcLJxXZeENhhuIzig0WRBeb4JC0KGMp65lpr2XqEEQ3QFC9wFsgt0BLwR/ITD8G+ap3UZb1dVcO+K'
    'zHPU2Djfh6tZJYGFiiIbZMxefTi7OHv18kuF8SSOofVQtbz1Pf00P0jiFQ5l9GerNE9A3YBNqNPq2ahl5AM8/JcmhSyHFdnNpCQb'
    'ALQo2IY9qOLqJi2a6nMZd76var3t8MzVoV/JNhvdRT0Oeu89drr8EHpBDrowIhoOEM2YgmG6vfazwtsUxDMB9MFhACeFFY/S6MQA'
    '+C0SCEP1YeKcd7NdJE/R1G06hQJVb+DDoyT6wGAwEfhrEsnkGZFJMTwSmYQ+MuNmV02aJeFjBJ7Q+Ah/HaC1CZ1wyCytFhoC033Y'
    'CxfBg4L3ZRJWUraYBb0g8plDOox0wag1uTrq1RKOME811QKge8XrB7+K94tSLwvMhBdbnTehfINg5UpnFK+Ch71Od84DEhD46wuI'
    'je0NvGOcBs68SCFJ/SOo0ypuMjBF8UqDS4Ed4Pu+wECwsSmwLgI8i8lgzmVjbbin1MfyUt15uN4PjapgVIv9vQoFi7EMvt2AhkNo'
    '1+gHIl7egs1BCMdzTXb1Y3lcPZx//LLsot2AH5wKTwPcS+DGj4Ib5TUlui6hCX9EYaFUx2Y880GwZtIhyDiZIND68Dcv6Df++oF+'
    'NWl9CLiPs1WIU9y+KlEQZHkstlRGMMhZQX4I5qXRKNoirTXYAci52WcvMFeXcJMCQCuSH3hxil4oBc3THxqUu4oYB1adASnMpiB6'
    '5zIRQ7UyKYuw84zITs34mdF7d8RMnC0AWqzYc8CGvBFpfqNzCDz2AvN3EZBHEArmXXNAyRl+tzhH6mOKXhiDBfqQ5gcW6MUYgCzO'
    'mFFNDYIWb5pZYIFvL83mMp2H5s0YcX2OG8KMyjz9+OySAQ4+X15DgDX0qoTPsZuodDcs3505HfbbAK0rARPlCUhPIOxEpW/SROdL'
    'rJFWxTKNkb7k91FculLSEQwgjrcMBFGc08NmSUrsMn2hOLxryCQhtKsGudyBepDPhs3CXsNtD9tZy2VBQVYGOhu+y5MxTn7ODoNr'
    'BTZeYOsyHDGYHG2iyNGSe5pgadar+EyQ1LlxZJ8ZOvxPRA0PhQ3DMcMX6ptKk6SIAAibi/KoOmhrphXH0JZ5M4F1AXA+iNfEhByT'
    'MIITQzJ2E2eNBg7twYNW4MSvsLCOqa+mOr+wlCtnnkxGjxlLd06rF9EvVzKul8TLdmUsA4Y+OmjPw9bJegIJc1F1AvgbkMfpyiub'
    'kqcqgP+eDuZPAz8dKGJ1aKFgbD21yALIfbuDbvzGwdjpy1e+PcAUgRg8V3eDGEPAcTeIxP14poLOPoKvUd7BBkEqghZTIm46gWA1'
    '6s2g2E8gq3d0IAe5it5p+JXXNuBE4alqhAvCU5DkJDN1QRFpFqOTh1C3B5y8sBVLZF+pxVvi0U6zo1g4MbSgsjlt4QhXTHPfte6A'
    'HG7ISxErqMOO7B1+IHtHH2Bu+/oAt7F2Bq9nHCISwWDaXWBxXLRpvdBv4aT1l1LjAzA5HaQ5TOpF78h81FFhPqsx7NKEtNYGNMAk'
    'BAdkRudSp6sUCGTswcMsB7m40XTkxuBQ/+uiASs8wHjkRstVYqkqDvH//yDZXefvqtiFp17Wfq7sMVxP04xC9Wi0CkJjNw4o50Sl'
    '28HX9Qb00yFaawhLHSd7Y9+8Bbs203tJ54vowbEONOOK2aLe7zQTL0u3aU6lqHXZXFGcTSKWTKkgdd+D1V2M4ApYPHhPdX99R8zb'
    'eTJ4IRk9v0k+b26Tl7oqshuNsQB5o+XAsmFvnh3M4WaFFq43aJtWWPl2ILfs8AroLIE+f3BdLNP1ZNgVXQhsBiT0gDYMpmiQxHyF'
    'YRIWQFh2Ji0qE9xWy5ap3UgbeOJBa45lfDwt/2NPgPEnsCcMTuQqWFPVHoxQWsVXmV9PIBw/V9O7Ov27QcKYePGzaiUS11BdoK2q'
    'IVsopoIIsKr/CgUVLCW0ZzDGYeJKNxBqI1Voy2AXwe23VbxxH9gHYIq+pYDOwfcKXN9MvQcxryRdNcmp5xZNlkrsdsH3KglcQPhv'
    'FQcgW+mXjYTe38Z40nmFpblNut5MyxQi7taaG7JiNQjfL/D9AG3REP/87/+BPk9KS7RFPHhUb87++Y36cHb+luEOEhN+/gQmVjU7'
    'tS+aUiVxHZsODKEVlgopkhfM35EHi3NbRZowc29jqhSxb7REN/XH5SbO11750eyzU9QK4t2OCgHc8WMKmaai4XMxLyA/yYiZwVi0'
    'gcsjA1JocUI4O81naniyjahpDIQSPVjpM6E/dvDEAE9PBbEHDhfdcCS+xo0PzGtP5cxB8KFzYJ64GDiuxKYf55SOXFUUwGKS9fkL'
    'gPIWGAeHHYAzPNGVfZ5QpAxkKfEACM8YlSk17kGoyzol21PpGjLp0389O1+8evPh3bsLpfMbSIHkrFY6MQqWZwEWwXdwZDdpWeQz'
    '8CJh4AIIuihcWQQoYm2PM9uDInobOR7bPjWw5DxUiZtSElJUDNOaEKaSuLLd9ZpMsZWF1QzCwywBh7gFOgB1V+mnMIBhc0dgDp0L'
    'uT7QAIJtlHWF2mHAyEmUMMbzfCZeE9TZ+1zyBrW04QC6piMn5ByeaR7xn0lLrsh+mhxMz1xCRO6XTj4Zed8Ow+sGDVH3weGpTrxE'
    'sj0YnEmC7BpxcAUY8EeWQs4hNXAGNbUdbNRDQtTD6vFZXnUii0f856EDCWNk+AQAR8+Q08W1qf0/H/kHP9U2thZzuKJzCnYZc7pY'
    'vT05xWoJTFHLMq42JGKcgcSmvAN20MTe0j1nK2eswd9XRc5EO9S6xgQsr/lQB54QXjN+NMAZiKQo5YLRCJz4WIU8fIZh4aLWn+oQ'
    'Aq8C9ScKmno1/ftg7PcAvTsXP/xnrLrQ5zE2UcL74YSFjnXihGKNHmWYO5CywPT7h/pPhGEvfCvPyaH1MOhZekuYCoQti7XHH99U'
    'GtMlQxgyjUfYioVlpaMxxqedd2lyNFFHTX6dF7f50bh/onIOkRAeyHShorb4U9Vxd0yiq+u62OEw2MUQ9It0q3ugzQYXcf0Icq9i'
    '2JxbkvEBAZtALhCGEFC6J7GfAT13FySzl1hgYIKAy9xqo7PsGGN3MPNoKD1gGIlw8CT6ALEkMMixRgEW9YmW1GXRlFQqBf9ITaC0'
    'YIk5obrdcJ91Cn5xSRu8pZ5eUa9JD+y6jHebdAlIl2DTSkpDqP8OXGtNiIFAcXEg0zdxbsoZagv4oAszzsfTru8hjgPrBsrVtp2S'
    '6fsYyKtlTTn/lNLX6RRs+1JHz/8ARj9vanCM8brgN3kxxVoQnUtN6Rl1Bk/B/y3TSgeX4GTiHbXGQowH8XKEx3PgIkB9zUcQFHgX'
    'vXg2doytLZ5Ty/qKSvHUu26wR7WDabMKQswa31VgD6Wj47YoE66z59pUBgmGeQEelVhPnKeukduUA0i9pioQfuYG9GYL4kSvkmQL'
    'FuayH2AHs++LNMcAMlBPVQ9hU4+fvvjD/JJwNNsj883Zz9bknmwJDP8U4K6lwQtAYUpj9h8cMHYOT8/tx0eMH/aEmXIXWkA8xEOx'
    'MpJixUmsX0+13pcFKI9ObGGnrS46Vu7boryudlijRDfz9lvYkbiMJbjXWU/8LzjEx+4eIIVxQmh4Icq41pjuUk6yKbZ6mqQl1ez3'
    'RjlgDCzTA1rqH5oU4cUoDhR457rGj6hdy5hqdCYEnKmzmmpz1HqYfsJqPaliD6xoPsJIYqxEJaypZDTWTcltsW5uyp2vA7lUYIvY'
    '3cynpSrL7/TWo6iVYpMGiSuCpIuSYTbavz4PMhzw8iEqprouEv5sKb2Ma1KIqi7FdY8PNEkMR2U948RiQqbmHH93aWAV+bK1Kv/w'
    '7NnjenLBgyEsAsFIHlIT4228eMipFUPYmFabzw8SnhtOS2THj/FCwmAiP7w8H0Va2WIyKba3XPEjx4d3Ih5snBWceqj0eSSRWJOD'
    'jbsOPQILfR30TZHj4D7Eylnh5r1QaoeSW+5d6eWm6U57zLM2ADYB+YHuJ5MeA/eX5hoT37w55msyx3LhpdeBPZR4G+5RNEvJNaBA'
    'KRmC7KsWNcS03bedxlv8OdB8awmv6/jR1J6vCPWKOV5rNd0EmquPdwgRkpf7S6X48xIcAIdo2AazQkUKj578ZfpkO32SqCdv5k++'
    'aqMrnwckBtkgPZC2Dj3sFSS3rTrt9lNTq4EZOVi0lai9BSft4eOBwbj/bguWd/mKOrF4+6rIdReKZ7JcsNRCZDEI76jVwnwf34/n'
    '3+WDzLg7Ojs5mj9/Vt3j5xNYFr79LX+7wCB8/vwFf3tLyfPR/AWNfVMALQdKdWhsg59/+jFQf6P+7oVfdaC+gwO0ZC4MMj7wGX+Q'
    'rndbkCGzFYAv29jOUCJlG0Ml8VVwZ9obPsLuLmWH8HADm8Tc5n6AdEjwL4sluVSwtUaAIAL4xXLJyu5IpogdjXSvTniUZhOHHhzL'
    '/+7duLOTR+8mePmhs6S9hrMKTvjOnYV6dCf43B/9U7czyyL18oqOcB8V2+LaUTrefyjgPe0rrg9d0GD0Eufyh8XvwesLA3bIXulw'
    'YfxSAvqctgT5htPLloxi8Q9yyAJu3Qk4zQf6aPHaWBt3UuaIVx3bK47Wi8ijyNyrg4TkGKwiPcVbeLYVCQkij9FM1VW/pr/ilIHu'
    'OO51PUNlIDyAhhb8oCbIGkRoHGm0APvIe95K9MzuBaHTl/sBeyYoH67NTPjSZBUF0qdgqzWD58d2T0zboZ21XG/ve7ws181W023T'
    'EqPv//UbG7/uhseCD+x4EyHJnrk8OjNbfE8vmXI7EKwDA0KHtAVwo3V+QVtR5WakHdrTSNoYpJDArY0aT2a0f9OZ8wsKQF9B0rR/'
    'd378slxuBKpkiLM4AYciCIVYSmh7t4IpdqFizHETl1FwdhIMlnghRd9FwavOlTkwuTu9TFfp0rW9IhkQ3GGrFy2OYT4Rogphl3UU'
    'iBEIJiYTTKgQIcEcDKdpQvqArmfAWIsIX8oQ6tDdjHZRbybGr1MzXTZB19apjZXf2ls4DrEPgDN0t8BeD919PzBZzsfaXfRuAfh3'
    '3g+AsT3IBkzbGihNgSATppVd+lVMrYAj/mgINUziTKJrtyc5KBcI4rZq1y2aevA74sZpigX5Xm6gYzaBYNyktT1ZqvopAhMDng/g'
    '7wg0r8LZQRtrGVpi1MGCiR+HZdOEJn3hdEF461Oi0XLk/MA/G2DRfAAUxegtqC/tvxowtJWEWgMH4UhMZQhy0v0HBDpgOkxLk65V'
    'MFuzjJF/fKDlGf3DAz67svUAs9DRGnB/xlwZfahpQV0Le7L1MHPEYbq8oYvC7nRfNNCrWuHrRAaBf7yzc73YafvPbfz2PFjfm2E1'
    'iJ0YtuuKx2L/HHVdHb3E+ETRDR96OqM/KCKVybmTtNphxRRv/1mnIcZ6jp/t1brWp7gWed65ROmMsoZ27l01c0aQNaVV7F0r560Y'
    'ybm85a/+bM/gzYfO7ZzxVmvmXn3DGYHSxOiYkJVf3jOtNqASGdHaUI3OUCgIFI2xBUeMPmW8W8FhLqAEL1CanSzdvWjdrxPhm8WS'
    'D+AFLEfT/fntUAij/Zpdr41msK5i3/opkF3g+e99qKf0Bw9tuuU+jNspWA2DbyBc2rHj0Zzz0TV3GE6/FngZ27HQLUrSZMxzHq0G'
    'uody2sTaTqJw1CYKRw8C8tgxwgqy/DsWFOYvFqiKi4WE+qyXo/8CUEsDBBQAAAAIAKoehl18qKcxFQAAABMAAAAnAAAAbmV4aXMt'
    'Y29yZS9uZXhpcy9jb2xsZWN0b3JzL19faW5pdF9fLnB5U1bIS63ILNZLzs/JSU0uyS8q5gIAUEsDBBQAAAAIAKoehl3AgRosPggA'
    'AFMYAAAjAAAAbmV4aXMtY29yZS9uZXhpcy9jb2xsZWN0b3JzL2Jvb3QucHnFWOtu3LgV/j9PwapdQIo1sje7AZpZqAvHcYJBE7uw'
    '4xbFZCpoJM6YtYYUSMqX3Qbo0/TB+iQ9hxddZjTezf5pgNgyeW48l+8cMgiCt1TTQpO80OyekpUQuhJ5SaUiaym2ZM3k9iGXlNB7'
    'VlJeUJLzktznFStzDatcS0ZVEgTBxNBn2brRjaRZRti2FhIkcy50rpngamJp6lzfVmzlCf4Cf07ct6T+SzWrWoqCKs/F6SNTSSU2'
    'Gyo964bqzK70aVRxS7e5p3kDR/ooSlrF7WdMzsS2zmW+quD7iqm7mFzTeyqZfppMQCBJe6LDLOP5Fk4UTbLzd/Psr6dX10CAZofB'
    'sXpSx95Jx3TN8P99LlUA1B/mH+cX59nZ5cW7+XvkWRimOiJrIUlNGCfhhMC/4Bgdf1yxLeM0KQRfB/FwcbjXZ0KdYNYoHdA8t90X'
    '84yIgZo3l5efRqUcJuirGGGPlpPs/dXNmz0/ObaNbFbmR1KsN0EUk93Nl71dkHWNOg4Js8ntflkLOol4hGcJWk+MUYHqTunP1iv2'
    'pMGM7OSCcxrajZv947styCtNt+UUVSLJ4FTx5MtkMinpmmSlqd8MybIt5HYYkemf2kyfGWGSQknydjG5gUgQBsw+nROsG62Al1aK'
    'doQfzt+fnv3dq5I0L7FkQizgmfGJUaa0tHq0fLIfPaVImyBnpumjDqmUQqo0kLSu8oIG0WL2krwg3568/N79WhoJ9LGgtSaX1+fI'
    'sCcV4MYZVVS5Umz9lPkizBCTnsIK/D5D07yJ5F/kQnDnEcCrOcCZBkaSExtGC3g5J+gdI4SUVBWS1QheBCqWPtKi0egCeyxEPZTG'
    'hdwCIv5ES4g8KgaYegDgiBJ3TEgdLIPPnwEVkAF871MDQaDj3z+oI2vZTMr8EpMhalkGqTRkxVOBCt48Gugn25znAHm/qGAgsp9j'
    '6GIfmjYi1r+haHTd6C4ouqkruuhCE+NOTNZArpdtnK6oEtW9TcqzRkqIDHYlpWOibynHH/Zv38OQ8FJiQE0Qk4mRdAqIzgHhC7LO'
    'q2qVF3f9cIIbSqgAyVaNCbYNP8I+YYrk2xXbNKJRiRE1R6W5JkUOtYLqC5AI6qBlKHJz8eeLy79dEAkJAmtAyCHDNg00MrICBnA5'
    'h3PmFTWyEDpAtjQNEs5RUafE55brsDOwr9AL4yD4sUSI+WIlOJ+k1ve4JPD0M8hEZTiQeGHLCvuOFA8YXhuNRNUV05izUP1dnLe5'
    'Lm6BTdLEfIYyCH9k0T96QZh9Vi/Cxcn0dT5dL3/+/ksEf/8BshzER60cSD/D30kemmw2k40UTR1+GyVNXWPZDIkFlClv6K+yzcS9'
    'b1m8PPoKw4zj0FsMsttbY5yGC+i1HYON98IgDiKUiETL32780JsvfvysjsLkKPqVtrtEWYy7FHMAhEw8KPgQ4DTnvxlvs62V7KAx'
    'PQy0Xq+Tsox2wcKKAPhDsJg6sgCNcMJNzxnsThsubdmXcPiT5PXrXfKT5LtX9jC/7xW84NUTYRbYwSaEdnZHKwTydd5UmjwgYvSR'
    'BKt7peDLyTKhVq7+H3IFKIizaA1xpmVC3gq7cMdq7BQtMDgEcoDjK838mbHSlJvJzH4M+7t7fv8633tRy2HpjAbAGHLA/WZv1/l/'
    'fDXi/JNd0AfxXEy9fVNLPvW3BiPoZK8xWAwKn50iFMYt7d0HEtnwcBHAGIY2bzcSW+v0PljGAMS1uXxYuekn2dB44JGxfziXWFKi'
    '2ZYCb/oKRN3S4i59l8N5o/5EErqRJO5bdN1+mr2IQOIAfb+MNklJV80mDG646ThaEJyKiJnFTO9tkf4bBScC9r1KCtqebt2S2PUC'
    'RjXyu5ScjOrr/OTEQAv6xmvZk9MuKQ3xkwn2xDqMDpni/up4wHs7k6lr/sOObyfqw33ftvK4vXXGtlHaG2i6P1rsp1Q7aFlRnWts'
    'xwUhHOdRM8va6xh+QCn6GXthGZcow0x7TGXYn0F0bMze84k32moYN37i3KZY2eQVtho/fIIJvlBRnerbkmBnUTuN0Z+PP4VD+wbH'
    'MbKiZS9xjOZBhZmVrL3hpyTwi1N7likC6ywgRwRaXfJPwXjoKQZtqRORPg8HO62r07xnTUuIyHOA7Qi0/YDWHebGggBLOONQEm/a'
    'V46x+YuYy1BMYBTsnj9KQW0vYP7agIOfmzitLDfb+wJp+B0XDzyIXY6PZ4MtFYvf7hJmpc1sUVj7Zv1yMZUEJe1i2GEzOt3fKkxf'
    't7ytDxDosHjae5wliPxtZa/GAdO0KEARMVcEcyswQlB6YG6B7dqILfaq8jWW7FmwpTA8oXN2dA/tGdE9vD63ckto0weeBBz8jj8H'
    '7G/uPgW0FMs9WIACLbE6QTkUJ9pvlzaVWIXBC/d8YMvWTANo5SCZTBtyyQLxqABXh/d8lwuY5YyvRRicWSpId9tc4Mah6X///R+X'
    'pPhSgAHYfz1wciwQPYdkPXYP8YbXZH3Wzi7uA9pTWxH9e00m7lDQSAF47WayHgg1M4h1iQs8FmafZDZe96e7j5w4/jmrfuhA2aIA'
    'Vj3K1ZCkGnomtHSoB7F2HqSV09sdZKjVvHSEwYWwr6WDHg+hbiANMOCmDVtrBiFvIxvuzOJp93YZDuHwsYZg0DKFuqU40oJgN093'
    'S+PO7MBqIFG5N9HUP44mZ1fzT/Oz0w/9REi7zyG7ZOouxdfV5OP52/nNR5wt6pzJDGFTcHwEYhyvwlXWheSAhQb4OvHe6e5Yv8kn'
    '4cApvXy0LtkyGLn5JjiQf/8nlzU1vrt/tb/sVqafapr68mqLPsUfe7S+5tOu+N3OM+eIJv8DUEsDBBQAAAAIAKoehl2XJsmnMAkA'
    'ACwiAAAoAAAAbmV4aXMtY29yZS9uZXhpcy9jb2xsZWN0b3JzL2luaXRyYW1mcy5weaVZ647buBX+76cgVASQAI0y2yIB4lYLbKdB'
    'MehussgusD8GhkBL9FgYXQxRcmY2DdCn6YP1SXoObyIp2p7ZCEjGEg8/nvs5JKMouumbhpUj6fqhpQ2hXUV2tGm2tHwgdVePA213'
    'nNQtvWec7PqBsCMbnmCIj0DGKvLAho41WRRFq9Vu6FtSFLtpnAZWFDDt0A8jgHb9SMe67/hqpb7tKd839VZOOdARXzT9z/CqwDr2'
    'WPOslEz2A9ckclVCufpVGBJ7XtPf37NBz7lnYyG/2DS83LOWapp4ReC56dsDHei2YSm51Ur4qa9Yk5J/ifXCX9XLp5o/pOQX1FQ9'
    'PqWrZLWCdUlucRAXRUdb0FGyKv7+8eOvxT9uPwEBSh5Hr7d9P0Ywa1WxHSn4nv75zdsYlbQWFAm5+p7wcVgLZqsaTDPCZKXSTNEn'
    'YvRzPe6FfrP+wLo4GrZRgmrj/TSUTCLgg6Yt91OHVif1CBw2tN1WdK0os4HRKn775s1f3iYp2UZRMs+ducimQ0VHFgskycDAwBk6'
    'Pb5nj/JXbMQTvlWAO40T94Ucp0PD7kDUFOUl/yYf+o5t5Mrj8DSzUO/Ag0cpKJp15LHHoOIjamvO6+4+SgVWEKDmxa5uWJwQUIr4'
    'gtzFCfwpeP07I3/LyXUYfepQT+g5/gKa4jAwzroRhm3DSl2xx5IdRvLxl/fDAEuDmeDLvBC4TvaZDh2wH0PgTk0leMYVrVh9xdfw'
    'D/ARN0WEZMHEkk1lDBVNdXcEHvvhKVYfUAFsbbu5MobSMqjPpiQ1F6whhcgp+GIT6JCGnFDsKCi7WvtMOuSGodT9zhmisKpAYQNu'
    'MU+TE8CP1Az40vS0gvSQL3JIZilgoTwLU2NluDrqQH8grOFstr+y63vxB0R+rmX77UghHMc90wnPLC4CdjY6JLHyQRs+ZPK7jWNo'
    'JepF84JyhJUxGN2cJ5mHtH+DS6uyoLnEkAYHRFcfjiCUKi+vTWlBn1DqZ8e6Yh1kGCwhWhl1t+tjXZwQ4MCGK6MDLbVg+3//+W8k'
    'xZXjfLaLdmdhnvyCdyfakWdf5QundHUQOzlARXY+V4+YPR4EI7kV9uU0DEgGQfjQ9Z+7KHVQAg9XlSTXJSW7+XT76+3NDz8CWt/t'
    'pP7y6+z6ItQApSnH+pT9+PG3FKQ60HooqAjEXFjahZB+NbVBoZB+lke8XVo/IMtvP3z6cPvhny8W5cWyGLNLe1sGEKnSEwDqE/5x'
    '0glMh9kDK/uhAjcTax3ZuTzizIiTb8oG0HOh4gl2B2pJEQoViL5jAyoumAEcHoDLu81KVWbxZU0aqJd3ob5mI6ml3VRIidheq8r8'
    'sygxUJo3br4QU0SGGlmLHcUintzIFH0P0mZzMRQQDT32lmZFMcbGCdqRtj8yiKpd/RhHx7apu+n3q2ieqhpadyq4MGiDvCa7yGSR'
    'qy9yla9Z3d5H89I6Vb0A4UpPcqEkK6rFSfUrtmuYlJz+R44lCy7MZPMhOF2PzgAtHcs9OJLwxJoJ+wuHkM28+AX2cXzkbORBghTE'
    'GTSzcaRUgyaBvjJfGmpjwIDhAkoPnZpRhgWwIkyuPmKzRbun2EKvzQzLsM99HPl8NfjRgfyibjhsAlgVfwGXthnBYQgr6HqT87gX'
    'uHSVJ1CTr3atVnFcCY3aDOH7Ny1tdCKQtMmVnrUny2VB0rtNIkohvFr8qd65mPPNnCDwwbaS980R+D9FYol4pE1dGc1bNMiloUNW'
    'fb24vfefyHuhEwhNaDe4ii/s0y0mxp5sKVRgnJ7B3owO5Z70XfPkQYmKIFIsafsJIn2An/yvhEKd46Paq5J+GjmUKuzMWux1Z8FT'
    'D6/DMoe1SdhRa1DwUhHM/eR+Yhxfmr4Ue+TMQRDWUgnSiJOI0HKbjx6AoTqjJoP5Cmek7gZTfz3pOYoacuxMbEM4IxsHRhjXNas2'
    'bQnNX12JXQLuC8sxw+34A3uC7Z+Swtu74aMTYGH2u27qM6jLTIGNuSDCBGU6seUShu+MHmCzXJ3CBLwG9tKCVCS975ZYYT/XwJhe'
    'xOe7603igrPGhf8+hB4MNA0+u8kSWAf/FxkkmTSpKVsi3pfLLePeFuSkuy0k4+zbRVHZrsCDDQjDQrVAJlM6C5g0fieT7eYl6TuU'
    'rM1m9kz2TFTrqDACSVOxsBRj7XEvnZZEZu6VPr6Y9YFmDSrxMphugF0wp105EzIzoh53cbze5VlIes4VpmYPLxxSL+NpKZt1FIJ2'
    'CTFtkZxaDfqmYTo4q/nOPhMbG1pVERsvGAt14a5LW9GWe9GXpPNo+QC5MVcttXhJQzADtPVQiiShekmJarryRcsGOwtaSmL44SIq'
    '1RrGVCubujrP3WY4hCCPxXKrTbbaXgNvWl0Xw7NffrqBVss4DbWLZTmccLVcpRgOUR92xsTjZhn7NsZy1J8fjGsbIkjgo4RzTR7+'
    '7E6d95o6ReZWw5wqp859ayaeZ1sJHV/nYdzqVmw7wUZXuj7sX70DHoB/pZs6/KUNhr9BZhwNHqFYgZESb++1dAb1we803VTuxxtm'
    'h9BZ09qvI89Nqfi4O23ICSqS3I0jpKooChT45yfd8Fp6vr/TPLXec5IyPqp79jtZZxY2Q89gUULN5+fyXVfdLa2U7GLr8cU68DdZ'
    'Og1V1DRUGb8KTNiWFhPHAmC4wJ2q5+TZaSsTsaMRROcMZACBHCKvUeGS+YkoUVskUTTE/kgEmVQeJu3D0AOzLVeMKhi1IkxwlHQG'
    'S52G2pCBw3V15i/KYHto2MhmSZRoaOaJLeqyWyUDgNBPjjVtzuEpCuR1YSdxDO/VW+fKAPtGCGrXydAP7dN8G8ycbplBfURKcm/C'
    '3XebiyjOoaVszrZT3VSFyYGRg2Efm7lIJ6hm7XqjsFjHHsdYHLuFzuounifAiubI7lQmTOStQ+JkUY8R2D+Lo0NgwRvCJsO/Z3P1'
    'Ja80FHDYTZ3T1Nv5StvcpMD6yonW5BVsynf4v+JNn5p1DHbodBzhHRY+cWQPTvCHQi0V+z39lgQiY74SCQlQ9kc895i5ltf1kY+r'
    'PO7sRcYLLzGccDx7ZP/sS4x3787inD31d96sLugF1xiLuD5/EfHc+4x3147rm6QhgvjidccfEto4SG5uLPwrEO9dXYQ4GVLiJav/'
    'A1BLAwQUAAAACACqHoZdMY7eIpMOAAA9MwAAJQAAAG5leGlzLWNvcmUvbmV4aXMvY29sbGVjdG9ycy9rZXJuZWwucHm1Wv1u3MYR'
    '/19PsWASmJQpSnLTIlXABK6tBEIcu7VlFOjpQvCOe6eF+XHgkrIUW0Cfpg/WJ+nM7C65S/LuZDsVYN8dOTs73/PbD8/znlV5zpcN'
    'q9uyFOWapWXGRCmbFB5n7B2vS57DgxteNlV9x96L5rpqG7YSOS/TgrN1y6WEgZHneQcHq7oqWJKs2qateZIwUWyqugGmZdWkjahK'
    'eXCgn23ytFlVdWF+19x8k+1iU1dL4Kv4bdLmOhcLw+zv8FPPVPJbIaO8Wq95bV6veZOoJzaNXF7zIjU0/gGDv2dVsUnrdJHzkP1C'
    'il4U6Zr/WmU8N0/0j9dCvgvZG37Da9HchQfBwQHMwWJrNj9J0CBJEhwkf3v16jJ5fvEaCFBa3zteVFXjwaiDjK9Yoo2dADsJRvED'
    'dvQDk019RnLVHKxXdgaKap7zVHK/G76sigL85Kf1Wp6xXMhmBoPnIWtEwcE7Z+CwBub+jvg27SbnMxAA9EAyNUlT36kvakbZ5jii'
    'N30EMtIEIVumG3IncN60TXxZt2Cwht92X9Wssf4MLLakiOIeqV9LMCiLY3YSmueyyWAUfNRi46vB/HbJN+CmV2/O67qqQ1uuN91X'
    'ehewVCJ9rwy4I8r4ol373i/D8NWWY6tUYHj738jgjH0jvZChqrMTsCHwGmnwU5pLUBQjXDuQp1mCJvAxOM/Iy64TB/ZVHgWqqB/K'
    '0RgQBrHXNquj70AIjhrJ2Ks5OH/JvWB29oQdstOTJ9/qj7ltH22e0Ty9nJt0+Q5COqnelxChY1nZR/ayKrniUEGIKx9DJHRBNvOA'
    'CXwD8byjf1QeBRGxCubKUGLFIL1h+EgQ5E3PirRZXgPXmkeSp/Xy2q89IRmKlbHF3ZV87M9+u5Lzx4FnZAjsXKDx0bqu2o1/GuCM'
    'iiMHv6hZtMICMzgxGfOZCmNxc/TsY/z0yRfp7P949tvH8EoeBjr1leahqzqmRnTx88tXr8+fPX1z/nmWoMdYZEQpmjotVtJf5ekN'
    'hAsqRvZAwzgGgXLDqKqLkvkrrxt59EENvY9EsQYxp14draBlLCDeiCbo7YImRPt2RfGY5ujeO5mibUuZImSCnoDqiClLj6AvNX4A'
    'H4kUv3P2Aztxhw6SrXu3LWHwb1mVjShbblvZNiSUjvoOQmpZ1Zn0rZJKhTcTy2YeWqGl6yu0w9eQ6QwLP0MWgkvVXDP4JVZ3LGXA'
    'PsW6W5U5dNZrXkJbrYv3ac3JQpKJRkI5SzNeU3sdWctqcEvVx6F8RDSl7nRJumzEDU8Ul26g8xSd4zxwq/A5fUCs7qq0z6o2zygl'
    'ev2IpZYf1ANXMi0lAg0FLaQuv07VHUqnvKHcQ17QTY9sD+9nc/X2KybvZMOL7Mi2esQur3HmciXW0MayzuzoDX4Lk2lZjimoM82q'
    '5iteQ4lGt4FD+A0qtuTfs0zUZOg7BqKAfMgGywPEZrFRxGCHiNhIFCTJ0ztIbAmS+p2OvgUMjpWm+iNCUb0gZBMUWiUvCMIRJ74S'
    'uxlZBLv40Hx7mQ2phhyDrqAoggTHh0wlE5gQS4xjnbPtBQFTGa0nIaJ55nc8onVeLXzvUMsWfHq6458u5TTJHlIdOcl0aRdFAD3s'
    'UBOZnvaVquwWZLAMYslseIsMGDsTOdXeFYGqvq4Mxt5Ub0U5pRBOj9nuwpfAoclB49vdGhLJQD/k5jJS2ZSoSgZJSoFzk+YtDyJq'
    'Migs/QbSURW3/0CIlSgz6C+2FIr/lBjzYTtB/1p6jXvGyNNkLdHkfLcliARFiB7/GMDvryctoQKWHKu7GC8mCLDZGRKnQ3bCwFtL'
    'qC4uDHZGVW2hh9FB1pCJqX8xNqfctwIPS1la3vkj+6AH2jwntj784BIWBdx4U8NVMMzVIcLE6BALRc83GPGzXc98Y5/QMkSoNCGd'
    '1DQuF90JonSz4QDaPoym8FSaeWfMs7sCyocW9s56fBeOB6uOQMHrKQTpWwHUWV5F8sT4Dh+p+PfOnHSYGtD5BWl7J5FL3H4YDzVy'
    'uN0Hphm+EIUo+SPZww9oTa3k4ElyQCpltRS0LIf2BujDhSBZBUMgczQ3WHRhCwRmVbu+7vohayrw9DLHEdCmWQO9Vnd+rYLqhDkJ'
    'k5hS3oeY0+WIaLoB0qsBxZAJ9qPzny6OX1z8evHyfAs7Q/Qgjl2b28vWoXw4b6RGZLxH2AmSQZtVAAfzyTa11VVHtV+N6NNKF0p8'
    't6cPSsRwVWlwmILDkE6Eg9Uug8ZlZkSeLmAhHtvVyEoxeGGlh0tGEAL0Qc1QtEhucqgM8ATB+GM287y5Ky5Vww3Hcotkzs6Cpash'
    'w0VF3Ujc2fLB4lggzgBMjJsEjFFqYE5a0o8pbRuZCuXT2NAeGNpaB+MquWcEIiKjQ66U9I5BdKMwbliEw/rPc1ADKrgu5djKgt8w'
    'VKB7nalFL3Gc0N91GAVob0N0iu8hh9Ngdjo3MpgX914wOzqdB+PGNikQrJOLKmtzFcUf1fdgv4iudf4IER/m9C9w9qdgSrUWRTPA'
    'v+2Yw1CrDrsNTfb60+cj7+rRowdCTABj/DZke7XEnOVlW/A6bbhvjDTwm4NI/HGvU+XMIwe4msGTHbjRH5gh1o4E+UdvEAqQUsEX'
    'wAwtaA8wVt4HVWPvv/rQzU3T3Ht7MYdt1Ifgi5ll+Dm60c4FcuJsvg93EB7snwTbkMXPr9/+zUEVBkpA0VXxYTZcARrCog3PB9gb'
    'nqsAYLjzV+Z3mlkB9lPQA7c7TCgs05ItOO4RV/kNsDUHD+a8gflSFNB2NDCuas2Nok0sAZZsjnJANbnhGHyPu8gFhOOxTJFjWizE'
    'uhUNClmkopSsLc10CrOs63bRIxa7a+Mb+i9artZDEIDPn1hvg56ZCbxxMzb9vlkeayLiMDl6ulSoSoGuSZ6f//T07YtL+BnDv9mj'
    'K2/+I6yS4POqVOukkTTjafB0YzTr5JpjQji7agwoFIBFF3h9IeDlzXa1iFjVvhiqXvC1u56edAww9OxkHmjWzTepUC+NrYeLsvrg'
    '+P9gLJqfVs6IsXy9BhYNry1vYzjrngDLYPRz4EeH0BZOcVFczg+Dq5Ie+D/GA/qPV/8KJqrQxB8KS1vSz19dPn3xwjKq1QuUuZx6'
    'rzUYlHvKVzzRWa0EjFtU2R3oaPviiYVg7Od/Gvz+9pM3LgBWENVH+h+wdeCePKAwk5sY+7gqso/qw/DVkTrB9HN3JMxCeVKeoyOR'
    'gSjxR5g7sJRSlt66I+HyHKZDjwoGcz9sb2HczamoUS93MnJ3K8c/36HHbQMdSUawwDSBhzKJhMzEGqBfoE+9G+d1gPJSdO9NEhzu'
    '6e7iqV1wvVjJq/e4n/4lsIIsNg0qOjdCHpI1HoAr/oi9DF9v5tkbeaiynS1WJBG+HuzKbfvrgYsVZ7P51B7Nli2TEWhRBtdH0WT3'
    '0N1S6Q4PDWwZnfIMrwfM9Up3+FyfAU2cBzmb2roAdEdieNSVCYiTs0GUkNCA25jXlulNKnK8rQDBoCbpjhqJJwph7ZLTNrC9H9zP'
    'prbNbwqMgt+PDr1gfOTmnADpffTJ85/3aY1XGewToK4DMOrJ3SUSEnDqvMfWk47Axxpqi2kekyMLQcDQHaucr++2xBM3L2wCc1yO'
    'hO7JuYYYrayPc7E4VutRCYY7NmPJhmai/jCWrGgfIIbjs7fBAaPS14Si3mIZBWC/vUJNGF9QBg4MpA5ncX8FX1C6RgB3qxu+qaFP'
    '3fZh4PX+2GoGYmL7jY7Zkc49dx/QaecZcnWaq6awv0O5HThimA5mOk3WT2AqFIqy9eC7F6gjMWsYMCZ5gYypvhGUsRyzs3qZ/jhz'
    'iu2cOkhn+L1Nzi/1qSXwGRbd+d7u5vdWUO1M/4rMif42zoFVmkdnb0CG1ySwKqhN5+FViTIrStpVP1JXRPCGiPf27cVz+nXUpPWa'
    'N/o2hYqLudsLi6otG5qEvm0qdXlp/ySXT1//fH75kGmGJ9kTKiIG1YLAV7rw4xLZBnAEtUBQl7WmsQ/T1j1ZwZIb9wKHJhNi/Rma'
    'kI/1p9vaOkcqHuZX0PVQioWuFrmDsTLrg0idBLFuHB90nBDemLsZMUyc+2DMNelNlbStyGLLdCCZsvYOqZLeurFlaLzpYhy0ZbQu'
    'CzFBT7vCDOv77qoz0EnDihgPxkwK9chjj4EGvHi6jD34z0NaQHL67gz7YKQBXo8e3XsGN/ajA735ouelkiXQpFT+ybalte+CIQAP'
    'I02uElzSDgxtjNuNNeel2SuTBHpP+/ywhhiS2Ym+hJbrsd2sOwZ3NDjaTNy9F9K6hEQjG4QPMcIesyXj9ZNimTRjI8tyznOdMhM8'
    'N2ndiDQ3DCdpDBvPRo+dEqEiDLvZtgJKfZF2dNPTuXZFd4VohpRpQutOUEVnH+ZGru70sjfe4q47jOtuCfVQNsEwANSRjCR27/yY'
    'PXMbBNu6D+3q+G90+WxZZHj04u+/E6mRFV7pPNajvMC6JBlMXQzde/FR3zNS81s3edUIxK2iXFW+uf3c30dSjv3vv//jOchwO3S0'
    'YqK3+e7omLJy7+CY+TttjbVrRMCH7Yr+OkisOoIjHS3Gu/dbxlvZN8UCKs4Hm2a0TNFo/n7MGrLVn5LI5Capifns71R84tCsD8bu'
    'puYu1d3VDMnrey8rd9ECRbYlSMXMRe6uFj3AJkan+y0rp9EtZcjub+T3oD5DEXM7/bVY70We4/Y47YbTLAM5goni1of9m67wDhjj'
    '6oxuRXuhXWGb63BUcIMDuzxYOdZjHNOP+4v2Lv7htxtiGasF27Kta9Ah1sNwSnXfPjYX76Nnry8uL549feF2VdoPoQIYn0R//Q5g'
    'k5DvYryzH7149U9EUZtU1FTvqhJvV2u1E6W0tWdiNdzONJ8qfjfwcxX48/Z8N82OYvwk+svJAAA5eg8WT7YN/LER9k66a/VhsrUb'
    'AxjHSsQtBtYRG/c1dPxShXM8rK0jjJEoMG3H7HSL6oc6RTl2fvVEuifFfUszFy/+B1BLAwQUAAAACADRIIZdXgFBEr4JAAA3HAAA'
    'JwAAAG5leGlzLWNvcmUvbmV4aXMvY29sbGVjdG9ycy9wYWNrYWdlcy5wec1Z627bOBb+76fgqFOM1LGVdBf9UReaIuO6RaZN0sYt'
    'sIvUY8gSHROWJZWUctlOgT7EPMM+WJ9kv0NS1zi97HaBEdpEInkOee4fTxzHGaT8Sig/ypKER0UmlZ+H0SY852rw6c+P3/HfYLLm'
    '0UYxsN+GKYvDIlyGijORFvxciuKahWnM7DkUK9acRRgWUZgweySWCFX4g5M0wWKmtmGSMKda5OhZJhRTEIPHYKyZqCIsOPttdnLs'
    'D56WoBDpBU+x5BoEF1zRukpkP14yV/E8lESzEgn3/IEDJQ1WMtuyxWJVFqXkiwUT2zyTBY6cZuAvslQNBnZMlctcZhFXqhqR3NDn'
    'YbFOxLIifolPy9kYIcnOz7msps95sTAj7TUqWvNtWK1xBwzPJNvSkZcJH7KJVcdLI9KQ2ZdXJZfXM9JFPaSOspgnQ3Yq1GbIZvyC'
    'kxmGA28wwL4saJ3AXSzScAvBMffrwWy6mJwevj6cHLxYvHz+bIalZ/ogjrpWBd/GztB8wsDr6t3YHV/zQZ94B0d2B64AqQqxFIl2'
    'jkSEiq0yyUgNhUjPGaRMuFSDxfPp6fEUhAeT5wfPpmAouU/UsJ8rnd/dx+NEpOXVHxsuU554+B6dhaN/7Y8ezu1vf/HzaH7Pe/yj'
    'MyTiQ69mOv3H5MWbJ9Mn4Pre0WxGYS5Gax7G2BvL7eBKyO1lKLnzYTCgkxwdHC+e/AoqsrLr7F2Ecg+23zNq2EsycllocxDzFVvE'
    'ywXiIIwK12OjX9gyy5KxVptYMXgYazj6WnzlemaeHpjI51Jm0rVKZpp7E2JboRQUNmZ36cANL69mITn8OmVPw0RxPYgIkQLBEeio'
    'clv7i4LLWEjXM9S0ecyX5Xm9OWLIUmNDuAJLeOraEUtkt2tPsF/Yg0ob78hXFzYoXXK8McJYatX0/NtooZDX45YsqkwKnLwJRF+W'
    'qVsvoOes9kfmjF7hJ+0yH3bWRGGuoz0ri7wsgteyROwU/Kp+FVuOueD+/pBFlNwCrb+GiRGWX0U8b6cF/7UhnF7lghIV/Bprxn1j'
    '9CTVegjox5AZBenMFtyIb//Vm+npPxdPDw5fTJ90JdrxGFbafYJVZUI9qOWLGQ46Zu9xwA9OR56niK7jrHialWk8JfK/oBxIAluq'
    'KmUaXoQioQy5Uxb3ZKZFGLatNKtf9Zz3F5TP2GkF0XjcCKZZGadFFLgmHnxVxBhjsJPjePiSIne9KsfYNUaiCGWBBQHbb0RFeSko'
    'GRiuvsqRk91teKVfgvtNIgEvimq93mM/BOxvtKP+PNuf0wBphsYorZnx+/PqOOOOFm7R7w1NfSeFtzVcKdgcAVEArIHaQ/FQYRGj'
    'e6MQp8utUQdKqgI4gOb6og5abpRnWHCcpbwe6yQ0eu6w0UzoPSkra5ItL0JK8QY34bBhgdoLb055cZnJDTvcO4E9emwIEpnyoK7T'
    'iJJ1ynlMLFdwgjXV1U8f/4SjoxgBZtHyjcAGWZ/ROsTSbQbIlYgNx9K4lETNQ4kPVLCCLTl0xqvz0KRQPS4rILJrVuY+O2BqTZDG'
    'ZlW25iDdkkxSYR98FNiSQZmjV8Mel8u1iNaYAiuJwqxaUlbmipd+h0iJxVcVCno6xWImdlcLev7nitH1HnoI8QBhEE4GNK0O3Y9m'
    'CkNapfoxRA9isiHshbh2HqIER/LQS0Fo5RT+pQRhZGcHP3qs0xpKnQ2cseOdjVoOvotsCfNs6plvyb79cJhkFFusV0qLLNPuq48n'
    '0lVG94EsJ4AeAunCLXpsrHv8RNcAaACAMtY3hlLtVbGrwffoFQuX2JL4Xa7DoscGwVKG5MmVw5JasTRMyB+vK8eIuz6Yh7gjdGCc'
    'RVKM3R39fV/hF/6f3VVz63LDKqEMjYRk/sfODRj3mYpk6YMOn4B+DBsNGG/9uop0W649PJ69PniBRGszHRwWqbVbj2hgRz1CZVis'
    'CFYYJK+QUaJ1E5Vy5biPxdb7Xafq8Vt1zxrxrfr57Ke3zvzxe1BxBZ0b0b0PZhjzl6jhVHg0+7c+hu792Ere5kzm+/O18b62cH3S'
    'LhjHPSBFtnOdSf8CK8z2taYtJNen/AYrNpbakT++2VRHh7PZ4fEzayitVUqKtX0slMBbDTxwCSkQKZQtbLiw9zf09MGpbwj2ejLJ'
    'ykRrjcUcYbKlvFapxtzTKd3dVS21DM2BOveG/z/iamMB/fNs/GB/f17f12oDVLcUfT1W5vameHEGf56zP3RRN77hOMiq+vRUm5pk'
    '89IotNKCZjMkXRMpuV/TrjA4z6d+BHH8qktP957zzpkPv1SkvuRLTRF70Cli3wFQd2On9pVGA43aqo6N9RSwuRE/NaDaGcM/dPDt'
    'f73zTm3tSHE2bmACa0YUS+tStx3bfr+31Vnnxy4c+CIW6JyOoHmblU1gN6v/yPE+VI5eddd6ft5KYD1vt0hWBwK1DvRcHQIzTt09'
    'Rl0JLQV8AQoW8B+WJ0gipkNjyidByCSjNkutc5ZDZBD4JlU916ubDKKZ65KdJUl2qXaHWm1Un71eW0Aa4zhLTl0/1HC9iaTW4Bbq'
    'FXnCO+eKM26yOKp3ibvMJIzW1yczCl24j6nwJxZytLEv0RJmH9XShASOwagASChMI6BMBZVmwhLWCd6VhGwekSwCd+wl5I/qQhIy'
    '03HDTVfKUm8KrHeOnf1K5aakktWqZs7Ndltd6xplYYMmeenZeir4TP77CkbWrzVBczgfCYinsatwB+CxTuna2fWLSBuGt+Yn7Nrr'
    'BPp0uwAiA3roVtj+o0OBNjJBz/rNv88TgoaIfRzfRBBCqNUfHMVZpBzPs72vO9Zk8UjfkXDlypUtpGbcZ89O3/yqWb8QukSSn9Rd'
    '6cp7HlluIo2SMqbbEdxAX4Eu1zxtw9mM3CS8wGsdd3RdpBIcUXN6m11U/tIxxQ0buM65LJem50kHczzdn+xbqNvjI4+LRVT4hKM3'
    '/FppvtQJNCnGdvxN6ex0psc1fCAkT3lZr6RY6oCGTx//XXU94uUi2+B30Gmp6qk6k1WxcFtu83rbavxAm96Nb/xFQtHepsPZ5e91'
    'N6UOea+tmW/OTTrHC6mvSz838tjOLZHnfm2PvL2eTJD7LdxD8PRWkDfXbE0J+g5c24BqXsV+1W7e1aA+sgLdUKQt5Ja2ziO2t7W7'
    'UL9stWKoLWIWP7JQUlA23aTZJdUDafmbJdZbrIt2nK65Z9QOFDR/X+n2BvhVDn8ECnfMwh4ciEopUWnqWZLHOChKCWeOzdk9KmX/'
    'DhNUf5Dxq1Td456lKxFTMQj2/YcPu5NSqE1Af9fxj6ZPDt8c9WaRS4RchLpYBpSdWz3r5rWyUVC9VBej/wBQSwMEFAAAAAgAqh6G'
    'XWyacpfhEAAAVzYAACYAAABuZXhpcy1jb3JlL25leGlzL2NvbGxlY3RvcnMvc3RvcmFnZS5wec076W7cONL/+yn4KRhAAmTZmWT2'
    '6GwPPo/j2fWuj8B2drFfx9CoJbZbY11DUnYMr4F5iH2GfbB5kq0qkhKlbh9JBoOvkbglHlVk3VVke543qfjHXEZpXRQ8VbWQkYS/'
    'ySWf/PLvn3+tf5M9DV4yA5zl1bIWZaLyumKtzKtL9v79wVvJ/Ipfc8Eyfp2nnFVJyWUQTXazTDLBk6yuilvoVAALZ/7y879ZWpcl'
    'PCZLBfMSlopErpi/zAsub6XiJSvrtlI8Y6IGSB7seLIUdcnieNmqVvA4ZnnZ1EKxpKpqRUuSk4lp+1HWlX2upX0S3D7JdtGIOuVS'
    'aqhNolZFvrAg38GrwafpXNSXl7BO033JVaxb3DEyXfEysWP26rJJRLIoeAjghMpxgUd1xouQnebyKmRnSLJc3cKTpi71TiYAmc0c'
    'HH4cI0HjOJhMJhlfsriQi+LKD9jWtyzLUzWdMPgocasf8COSG4DR7zKCtaVXcd2qplV+Nww/c4/AeSHztraQbvpJD/XCwVjmHe8e'
    '7Yfvds//Eh7t/nV6dHAcogBAy+k5PXx/dv7Pd/vh0cn74/N3JwfH52fh2cH/7YfUenriXQwBSpVxIWbOQt/u//34/eFhyBT/qGbn'
    'ouXDGSovOaxt9nKnbw/6fXOQjYrYDzxLMukDJXQ3/5jyxuV8dK5B7X9scsGznnhA9ugmERWIt6+JQ1gzBoONwL7ckSTFCahBJbhs'
    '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'
    'LDT2etneO7hDY81++4fPlmHRer25w8JJcyAW5o1X3tV61fJ3KPimMEUDo74D7zP5j3g9Xi+g2+WdCXCPHB+5u1umtdz76rizB9Vp'
    'guSujszuIjaXcj3kNZiypkMkH0Iy8FIeNoPtPfBqKNY88Zy8fUu6S9sNp0s8dW/5sr9QV9ldW7WLEAWTAgs8xdYEkA++S6gIlu1+'
    'Xz8AYivqQZNdpfsBRRd29PZBisPue5DXvrGGWbxODPe07Xsr5oWO+W3mNqYf/P2kL8EhW873XzCYy6Ab+qFxTdvmsiYxDRb41H2l'
    'dz+FIbOjWGaFVEKDSyeu+jGwOyvpARP/nHn3oOib4rA5XiS33XbKeeG1f7DyRyPEMcKnQxSZx3QUYTcTRdS9FJlQnNyYBvRsA08i'
    '2+v4o/8BUEsDBBQAAAAIAK4lhl11oGe8NTQAAL7QAAAaAAAAbmV4aXMtY29yZS9uZXhpcy9yZXBhaXIucHntfdt23EaS4Du/Ihfq'
    'HqLsqqJ8GZ9Zarg9sky72dZQPKLU3TMUuwQWUCRMFFAGqkSxaZ7TZx7maR7m7Prs7sN+wn7Cfo2/ZOOWNyDrQkryuudsHVusAjIj'
    'IyMjIiMiIzOjKNoqs7d5M6yzWZLXWz/9+Je1/20dXSRNpj5VP/3lR/Wc6qnsbTZezKt6uLX1PGuq4k3WqGQ8z6tSlckUfkzqaqpm'
    'RVKWWT2cXau8nFeqzpJCjavpNClTKF+mql6UjZpfZFMA9G12rdKsyc9LeFxkze6WUgN1mL3JajVOiiJL1VU+v6gWc2h+VuTjfK4W'
    'Db6sykleTxNsnursQ5VrjU/eqKI6P4fahAGiP4QH6iybVHVGWCSTeVZTzcdUp0G8AOUmTzM1vqiraq6uLjJ8BAQYVwR+WqUZt5aM'
    'L3RjFwCuAJRy7B78WxXJHFqeLEp+jyTMkuYacZlnzXwHECqSMQN6ns0XNTTONAa6Loq5mgG0Zp7NqGpJxGjyIivnxbVqroAs1RVQ'
    'O8mLRZ01WwCHax8B6ZX6WAUpxJ+ffvwX+/2//58tfPJvmzDETz/+OxX+F6XpCQNMP3/6139X//TspXr8fF/9dv/5PhX7MQThf3ee'
    '/E+DDMFyieC8ITyp3aqeE2ttRcDUW8Rvo9FkASTMRiOVT7EADEJZzanbQBt51izOZnU1zppGP6nMt1nV5G9nyfxCP6gzU+1iMc8L'
    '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'
    'jMgtsu2MJ97lm0ZkTZ2JQqy3TQk/9pTwtkElGo+fJYXeoZg1T/rXVC2r1VMIJkLKxO6KV1Wp1GMzDB7Q7svuf/rTk9NxEjZ9D/b5'
    'yniqiwnAcGzoN1BLAwQUAAAACADtIYZdkwbXMgMAAAABAAAAMwAAAG5leGlzLWNvcmUvbmV4aXNfY29yZS5lZ2ctaW5mby9kZXBl'
    'bmRlbmN5X2xpbmtzLnR4dOMCAFBLAwQUAAAACADtIYZdIvQMVCwAAAAuAAAALwAAAG5leGlzLWNvcmUvbmV4aXNfY29yZS5lZ2ct'
    'aW5mby9lbnRyeV9wb2ludHMudHh0i07OzyvOz0mNL04uyiwoKY7lykutyCzWTc4vSlWwVQBz9JJzMq1yEzPzuABQSwMEFAAAAAgA'
    '7SGGXQf+CSsjAAAAJwAAACsAAABuZXhpcy1jb3JlL25leGlzX2NvcmUuZWdnLWluZm8vcmVxdWlyZXMudHh0K6hMScwryUy2szXS'
    'M+Diik5JLYvlKqgsSS0ugVK6yfllXABQSwMEFAAAAAgA7SGGXUOMpN8IAAAABgAAACwAAABuZXhpcy1jb3JlL25leGlzX2NvcmUu'
    'ZWdnLWluZm8vdG9wX2xldmVsLnR4dMtLrcgs5gIAUEsDBBQAAAAIAGUhhl2N+sERNgEAABoCAAAZAAAAbmV4aXMtY29yZS9weXBy'
    'b2plY3QudG9tbHVRS27DIBTccwrEsopR0kpVVck+Qi9gWRXBr8lLMVDAab3rIXrCnqQPiBJvyorPzLyZod/PaMYmLjHBNLAAHzMG'
    'iLzlvYiQZp+cM7FrH5/EhovPI4ARA6ukvdLvYEfCrqCyvL1OkJRgrPfBnUCngVk1QUZa+MLYaBdAsDOEiM7m663cya1gI0Qd0KfL'
    '7UsG8wDaEXThYA9ogf9+//BqmMekEnDtjKEhLnBFdgJ4hYF7o6yFIK6ZGr+kY9Xt2ge52+VxngKA1VgjM05L+GVUNqHu2nvytGHD'
    'LYd0xZsyzZo6kNC5VEYjIKZcVd1R0LNY82s8Ytx6uLYitcHnSaHNxeUy5apWT2WrA0T5hnYcGP1EYfZCkj5abeaxnovUXRn6j0Yz'
    'qqQuDgpFu8mrhHs0mBZ5is4S/Q9QSwMEFAAAAAgAAyCGXYvvEK2eAQAA1QQAACAAAABuZXhpcy1jb3JlL3Rlc3RzL3Rlc3RfY2hl'
    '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'
    'SMjCxo8mXKku52BPXU4U4Q8GSiWrgVIym+FdS2t39dE4ELv/mYyjeLP+AFBLAwQUAAAACAAUIYZdty4gSmwCAAB7BgAAMwAAAG5l'
    'eGlzLWNvcmUvdGVzdHMvdGVzdF9yZXBvcnRlcl9jb2xsZWN0aW9uX3N0YXR1cy5weY1UTYvbMBC9+1cIXdaBYHpe8GFJsrAQ2rLN'
    'LQShtcfJUFlyJTlNKPvfO7IVx9lk0+pgpNF78/lkrBtjPWs1eg/OJ0llTc00HNBlxQ6Kn2AZ9phX+XuOVTVGlCi32jh0J8y8N4Ad'
    'oyyEu5GjeB5jHAWr5QnxNdh+eOkhSZJCSecG0swoBYVHo8N961aUtUtP+WfhOJMOJo8Jo1VCxYJdNNJ6lEoUA12gE3t0+KZASF0K'
    'bbzYgVR+d0wdqCp6CMuFTFg+SiurTQlK7KXCko7pnwEbFnfeWLkF/sguL7rLUQqVRAUlwVa2heldKFhr7E2HPZKy2Bp7JARvwNbo'
    '3Jl17bnjwKGApnPuj01Iln8fmIt7xBqc68vjtWm1Z15SF6nZGqmaa9L7pWl0fJ8M214l1OVBQ+l6M+17n3ffSWZbnZ4ZpvVNGxgn'
    'baS9jzMizDEj9YD1i1+tVBGQjfrqOhVNqfan19XL05LfZD9L5SDtA5JJlFj4dLLmUTB8cyfmNevjWB3frL9s1tz1Rk5lDxK66fhF'
    'pzE0o7dHymVVq9SRkdJpEuh2YQyxP5mHA0WdJJcPokJdot4KODTUaydgjzS/on8L1CaJVgSR//stpPdnGH8b6YUEYqX5UOaUVQiq'
    'zLk19A47VXU1UHoEBboYbBeOitZa0D7nrT6TYvoyxuguRHA8Ik/uayu254a4xoOMqH5+nysgwsKA92DRH7sJF7TDQqrbI/7AlK03'
    'tRzUEY9U7f+Qr+Te+Zh9Wy4Xs9Vi/rnGzBvt9tT9h6G9D92oouOTaIL+kwQrJoSWNQjB8pxxIWqJWgjeq2f4RwcrtfovUEsDBBQA'
    'AAAIAIYghl1u3l8IjwIAALMHAAApAAAAbmV4aXMtY29yZS90ZXN0cy90ZXN0X3NuYXBzaG90X21hbmFnZXIucHnVVUtv2zAMvvtX'
    'CDoMcpF5OQzrA8hp63EPtNsuQUCoNp2otSRPktv034/yI7HbZimGXeaLTYn8SH38RCtdWxeY9Ynqvm69NUnprGa1DJtK3bB+4xuZ'
    'g1NAXZeqwsFujAoBfegCByvTNr8bwgkt3ySdg8Gt8pnPN6jlsP8lrl0HGXDiY2TtNzYMXte9/VkauUaXJEleSe+frn+n7F7s6ojm'
    'R+kxvUgYPQWWLK6Dl/cIlZUFODKdyoOihRqdVt4razxIUwBuZR5AFcJjVfYQ8XlQYbNjgnLECqV7/KQc5sG6R5Ey6VuHfUybfnBg'
    'i5ZUEV1S9o7x4bSeTwJ0dyhyf3JMsYNKJwE+0kjue07F1EFjkLTfA2eRB9EGPcGhA2dEL7pw+auR1T5fFr1FSi/QtkD2hs3t6enp'
    'LL7m8yMoMXsW1fUHlA/HUfriY/86SFWkWcSpoGh0LdJZR8RkbQratnCEfCWVRy9+yqrBS+esS6etG3Vjknd58X6VJlNxlZJkUYAM'
    'VqucBFZXMkcoLHowNkDd3FTKb2DoOVgHFUZBRjn8P1prK2svt+DTO5tZn/XH5tQKVSBgWRLG4ut1S67gytySjQVPXyD6QHP64BcC'
    'xt1pJT3W/xE1US/CSN7ryt4IfpLFaUjFzdhy9XcAQde7+Kk+GnNn7IOBbgzCPbo4ckB50krHCpDZquwfieFwbw9J4/jUOExxIVvv'
    'yGB7V/zo3jukmRtwGwSa3BbKrBe8CeXbM/4CyJLHwPjFV0s+pYuvKAU/P8/m/FmpXaoHpwJ2udpS4hjwIqJRV55lf8V0uMI1bkcj'
    'Ysb4D+ObOv6fsMhOugL5KycHqSJRJQMwUiMAW9BxALRUBoB3EPvfKa3SIP8NUEsBAhQDFAAAAAgAIyGGXc1RHL3RCwAA0BsAABQA'
    'AAAAAAAAAAAAAKSBAAAAAG5leGlzLWNvcmUvUkVBRE1FLm1kUEsBAhQDFAAAAAgAqh6GXQj0G+25AwAA6RAAACUAAAAAAAAAAAAA'
    'AKSBAwwAAG5leGlzLWNvcmUvZXhhbXBsZXMvc2FtcGxlX3N0YXRlLmpzb25QSwECFAMUAAAACAB7IIZdhbHaoXoAAACPAAAAHAAA'
    'AAAAAAAAAAAApIH/DwAAbmV4aXMtY29yZS9uZXhpcy9fX2luaXRfXy5weVBLAQIUAxQAAAAIAKoehl0zFetFhBEAAIRIAAAbAAAA'
    'AAAAAAAAAACkgbMQAABuZXhpcy1jb3JlL25leGlzL2NoZWNrZXIucHlQSwECFAMUAAAACAAGIYZdPHnbxMIVAABTSAAAFwAAAAAA'
    'AAAAAAAApIFwIgAAbmV4aXMtY29yZS9uZXhpcy9jbGkucHlQSwECFAMUAAAACACqHoZdfKinMRUAAAATAAAAJwAAAAAAAAAAAAAA'
    'pIFnOAAAbmV4aXMtY29yZS9uZXhpcy9jb2xsZWN0b3JzL19faW5pdF9fLnB5UEsBAhQDFAAAAAgAqh6GXcCBGiw+CAAAUxgAACMA'
    'AAAAAAAAAAAAAKSBwTgAAG5leGlzLWNvcmUvbmV4aXMvY29sbGVjdG9ycy9ib290LnB5UEsBAhQDFAAAAAgAqh6GXZcmyacwCQAA'
    'LCIAACgAAAAAAAAAAAAAAKSBQEEAAG5leGlzLWNvcmUvbmV4aXMvY29sbGVjdG9ycy9pbml0cmFtZnMucHlQSwECFAMUAAAACACq'
    'HoZdMY7eIpMOAAA9MwAAJQAAAAAAAAAAAAAApIG2SgAAbmV4aXMtY29yZS9uZXhpcy9jb2xsZWN0b3JzL2tlcm5lbC5weVBLAQIU'
    'AxQAAAAIANEghl1eAUESvgkAADccAAAnAAAAAAAAAAAAAACkgYxZAABuZXhpcy1jb3JlL25leGlzL2NvbGxlY3RvcnMvcGFja2Fn'
    'ZXMucHlQSwECFAMUAAAACACqHoZdbJpyl+EQAABXNgAAJgAAAAAAAAAAAAAApIGPYwAAbmV4aXMtY29yZS9uZXhpcy9jb2xsZWN0'
    'b3JzL3N0b3JhZ2UucHlQSwECFAMUAAAACAB7IIZdgrdFKlEAAAB8AAAAIwAAAAAAAAAAAAAApIG0dAAAbmV4aXMtY29yZS9uZXhp'
    'cy9jb21wYXRpYmlsaXR5Lmpzb25QSwECFAMUAAAACABoIIZdakdVCh8BAADIAQAAIQAAAAAAAAAAAAAApIFGdQAAbmV4aXMtY29y'
    'ZS9uZXhpcy9jb21wYXRpYmlsaXR5LnB5UEsBAhQDFAAAAAgABiGGXV2qG9DOEgAAOU4AAB0AAAAAAAAAAAAAAKSBpHYAAG5leGlz'
    'LWNvcmUvbmV4aXMvZGlhZ25vc2lzLnB5UEsBAhQDFAAAAAgAqh6GXeRfTh04CAAAGhcAABoAAAAAAAAAAAAAAKSBrYkAAG5leGlz'
    'LWNvcmUvbmV4aXMvbG9nZ2VyLnB5UEsBAhQDFAAAAAgAqh6GXf0OQmzPDAAA+yYAABsAAAAAAAAAAAAAAKSBHZIAAG5leGlzLWNv'
    'cmUvbmV4aXMvcGxhbm5lci5weVBLAQIUAxQAAAAIAKoehl255NbwCwcAADkUAAAgAAAAAAAAAAAAAACkgSWfAABuZXhpcy1jb3Jl'
    'L25leGlzL3BsYXNtYV93YXRjaC5weVBLAQIUAxQAAAAIAK4lhl11oGe8NTQAAL7QAAAaAAAAAAAAAAAAAACkgW6mAABuZXhpcy1j'
    'b3JlL25leGlzL3JlcGFpci5weVBLAQIUAxQAAAAIAA0hhl2EqcssywkAAM8iAAAcAAAAAAAAAAAAAACkgdvaAABuZXhpcy1jb3Jl'
    'L25leGlzL3JlcG9ydGVyLnB5UEsBAhQDFAAAAAgAaiCGXfE1m5lhDAAAnS4AABoAAAAAAAAAAAAAAKSB4OQAAG5leGlzLWNvcmUv'
    'bmV4aXMvc2NoZW1hLnB5UEsBAhQDFAAAAAgAcSCGXd+wO0DCFAAAfEgAABwAAAAAAAAAAAAAAKSBefEAAG5leGlzLWNvcmUvbmV4'
    'aXMvc25hcHNob3QucHlQSwECFAMUAAAACABuIIZdF0RY3u4GAAB+EwAAGQAAAAAAAAAAAAAApIF1BgEAbmV4aXMtY29yZS9uZXhp'
    'cy9zdGF0ZS5weVBLAQIUAxQAAAAIAO0hhl37zqPpJwEAAD0DAAAqAAAAAAAAAAAAAACkgZoNAQBuZXhpcy1jb3JlL25leGlzX2Nv'
    'cmUuZWdnLWluZm8vU09VUkNFUy50eHRQSwECFAMUAAAACADtIYZdkwbXMgMAAAABAAAAMwAAAAAAAAAAAAAApIEJDwEAbmV4aXMt'
    'Y29yZS9uZXhpc19jb3JlLmVnZy1pbmZvL2RlcGVuZGVuY3lfbGlua3MudHh0UEsBAhQDFAAAAAgA7SGGXSL0DFQsAAAALgAAAC8A'
    'AAAAAAAAAAAAAKSBXQ8BAG5leGlzLWNvcmUvbmV4aXNfY29yZS5lZ2ctaW5mby9lbnRyeV9wb2ludHMudHh0UEsBAhQDFAAAAAgA'
    '7SGGXQf+CSsjAAAAJwAAACsAAAAAAAAAAAAAAKSB1g8BAG5leGlzLWNvcmUvbmV4aXNfY29yZS5lZ2ctaW5mby9yZXF1aXJlcy50'
    'eHRQSwECFAMUAAAACADtIYZdQ4yk3wgAAAAGAAAALAAAAAAAAAAAAAAApIFCEAEAbmV4aXMtY29yZS9uZXhpc19jb3JlLmVnZy1p'
    'bmZvL3RvcF9sZXZlbC50eHRQSwECFAMUAAAACABlIYZdjfrBETYBAAAaAgAAGQAAAAAAAAAAAAAApIGUEAEAbmV4aXMtY29yZS9w'
    'eXByb2plY3QudG9tbFBLAQIUAxQAAAAIAAMghl2L7xCtngEAANUEAAAgAAAAAAAAAAAAAACkgQESAQBuZXhpcy1jb3JlL3Rlc3Rz'
    'L3Rlc3RfY2hlY2tlci5weVBLAQIUAxQAAAAIANYghl24YSvCLAMAAAsIAAAqAAAAAAAAAAAAAACkgd0TAQBuZXhpcy1jb3JlL3Rl'
    'c3RzL3Rlc3RfY29sbGVjdG9yX3BhcnNpbmcucHlQSwECFAMUAAAACAAyH4Zd3AhlLNoBAAByBAAAIAAAAAAAAAAAAAAApIFRFwEA'
    'bmV4aXMtY29yZS90ZXN0cy90ZXN0X3BsYW5uZXIucHlQSwECFAMUAAAACAAyH4ZduONy7EADAABMCwAAKAAAAAAAAAAAAAAApIFp'
    'GQEAbmV4aXMtY29yZS90ZXN0cy90ZXN0X3JlcGFpcl9leGVjdXRvci5weVBLAQIUAxQAAAAIABQhhl23LiBKbAIAAHsGAAAzAAAA'
    'AAAAAAAAAACkge8cAQBuZXhpcy1jb3JlL3Rlc3RzL3Rlc3RfcmVwb3J0ZXJfY29sbGVjdGlvbl9zdGF0dXMucHlQSwECFAMUAAAA'
    'CACGIIZdbt5fCI8CAACzBwAAKQAAAAAAAAAAAAAApIGsHwEAbmV4aXMtY29yZS90ZXN0cy90ZXN0X3NuYXBzaG90X21hbmFnZXIu'
    'cHlQSwUGAAAAACIAIgCsCgAAgiIBAAAA'
)





def _validate_nexis_core_archive(archive: zipfile.ZipFile) -> None:
    """Enforce the small, regular-file-only layout expected from recovery core."""
    members = archive.infolist()
    if not 1 <= len(members) <= 64:
        raise zipfile.BadZipFile("unexpected member count")

    total_size = 0
    seen_names = set()
    for member in members:
        parts = member.filename.split("/")
        mode = member.external_attr >> 16
        file_type = stat.S_IFMT(mode)
        if member.filename in seen_names:
            raise zipfile.BadZipFile(f"duplicate recovery archive member: {member.filename!r}")
        seen_names.add(member.filename)

        # Some ZIP creators store Unix permission bits (for example 0o600)
        # without storing the Unix file-type bits. In that case file_type is
        # zero, so accept the member based on its ZIP directory marker instead.
        if member.is_dir():
            allowed_type = file_type in (0, stat.S_IFDIR)
        else:
            allowed_type = file_type in (0, stat.S_IFREG)

        if (not member.filename.startswith("nexis-core/")
                or not member.filename
                or member.flag_bits & 0x1
                or member.filename.startswith("/")
                or ".." in parts
                or stat.S_ISLNK(mode)
                or not allowed_type):
            raise zipfile.BadZipFile(f"unsafe recovery archive member: {member.filename!r}")

        total_size += member.file_size
        if member.file_size > 512 * 1024 or total_size > 2 * 1024 * 1024:
            raise zipfile.BadZipFile("recovery archive exceeds size limit")

    try:
        compatibility = json.loads(archive.read("nexis-core/nexis/compatibility.json"))
        expected = {
            "application_version": NEXIS_APP_VERSION,
            "core_version": NEXIS_CORE_VERSION,
            "schema_version": NEXIS_SCHEMA_VERSION,
            "recovery_payload_version": NEXIS_RECOVERY_PAYLOAD_VERSION,
        }
        if compatibility != expected:
            raise ValueError("compatibility metadata does not match this application")
    except (KeyError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise zipfile.BadZipFile(f"invalid Core compatibility metadata: {exc}") from exc


def _decode_nexis_core_zip(encoded: str) -> bytes:
    """Decode and verify the embedded recovery payload before it is usable."""
    try:
        payload = _b64.b64decode(encoded, validate=True)
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            _validate_nexis_core_archive(archive)
            if archive.testzip() is not None:
                raise zipfile.BadZipFile("CRC verification failed")
        return payload
    except (ValueError, _b64.binascii.Error, zipfile.BadZipFile) as exc:
        raise RuntimeError("Embedded NEXIS recovery payload is invalid") from exc

_NEXIS_CORE_ZIP = _decode_nexis_core_zip(_NEXIS_CORE_ZIP_B64)

import urllib.request
import re as _re


# ─── libadwaita compatibility ────────────────────────────────────────────────
# NEXIS uses Adw.ToolbarView (libadwaita 1.4) and Adw.AlertDialog (1.5). Older
# distributions (Ubuntu 22.04/23.04, Debian 12, Fedora 38 ...) ship older
# libadwaita, where those do not exist and the app would crash at startup.
# Where they are missing, equivalent stand-ins are provided. Where they exist
# nothing is changed (set NEXIS_FORCE_COMPAT=1 to test the stand-ins anyway).
_FORCE_COMPAT = bool(os.environ.get("NEXIS_FORCE_COMPAT"))


class _ToolbarViewShim(Gtk.Box):
    """Minimal Adw.ToolbarView: top bars above a content widget."""

    def __init__(self, **kwargs):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, **kwargs)
        self._top_bars = []
        self._content = None

    def add_top_bar(self, widget):
        if self._content is not None:
            after = self._top_bars[-1] if self._top_bars else None
            self.insert_child_after(widget, after)
        else:
            self.append(widget)
        self._top_bars.append(widget)

    def set_content(self, widget):
        if self._content is not None:
            self.remove(self._content)
        self._content = widget
        if widget is not None:
            widget.set_vexpand(True)
            self.append(widget)

    def get_content(self):
        return self._content


class _ResponseAppearanceShim:
    DEFAULT = "default"
    SUGGESTED = "suggested"
    DESTRUCTIVE = "destructive"


class _AlertDialogShim:
    """Minimal Adw.AlertDialog for libadwaita < 1.5, built on a modal window."""

    @classmethod
    def new(cls, heading="", body=""):
        return cls(heading, body)

    def __init__(self, heading="", body=""):
        self._heading, self._body = heading, body
        self._responses = []            # [(id, label)]
        self._appearance = {}
        self._default = None
        self._close = None
        self._extra = None
        self._handlers = []
        self._window = None
        self._answered = False

    def set_heading(self, heading):
        self._heading = heading

    def set_body(self, body):
        self._body = body

    def add_response(self, response_id, label):
        self._responses.append((response_id, label))

    def set_response_appearance(self, response_id, appearance):
        self._appearance[response_id] = appearance

    def set_default_response(self, response_id):
        self._default = response_id

    def set_close_response(self, response_id):
        self._close = response_id

    def set_extra_child(self, widget):
        self._extra = widget

    def get_extra_child(self):
        return self._extra

    def connect(self, signal, callback, *args):
        if signal == "response":
            self._handlers.append((callback, args))
        return len(self._handlers)

    def _answer(self, response_id):
        if self._answered:
            return
        self._answered = True
        window, self._window = self._window, None
        if window is not None:
            window.destroy()
        for callback, args in list(self._handlers):
            callback(self, response_id, *args)

    def close(self):
        self._answer(self._close if self._close is not None else
                     (self._responses[-1][0] if self._responses else ""))

    def present(self, parent=None):
        window = Adw.Window(modal=True, title=self._heading)
        if parent is not None:
            window.set_transient_for(parent)
        window.set_default_size(440, -1)
        window.set_resizable(False)
        window.add_css_class("nexis-popup")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{side}")(24)
        title = Gtk.Label(label=self._heading)
        title.add_css_class("title-3")
        title.set_wrap(True); title.set_xalign(0)
        box.append(title)
        if self._body:
            body = Gtk.Label(label=self._body)
            body.set_wrap(True); body.set_xalign(0)
            box.append(body)
        if self._extra is not None:
            box.append(self._extra)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.set_halign(Gtk.Align.END)
        default_button = None
        for response_id, label in self._responses:
            button = Gtk.Button(label=label)
            appearance = self._appearance.get(response_id)
            if appearance == _ResponseAppearanceShim.SUGGESTED \
                    or str(appearance).endswith("SUGGESTED"):
                button.add_css_class("suggested-action")
            elif appearance == _ResponseAppearanceShim.DESTRUCTIVE \
                    or str(appearance).endswith("DESTRUCTIVE"):
                button.add_css_class("destructive-action")
            button.connect("clicked", lambda _b, rid=response_id: self._answer(rid))
            row.append(button)
            if response_id == self._default:
                default_button = button
        box.append(row)
        window.set_content(box)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", lambda _c, keyval, *_a:
                     (self.close(), True)[1] if keyval == Gdk.KEY_Escape else False)
        window.add_controller(keys)
        window.connect("close-request", lambda _w: (self.close(), False)[1])
        self._window = window
        window.present()
        if default_button is not None:
            window.set_default_widget(default_button)
            default_button.grab_focus()


if _FORCE_COMPAT or not hasattr(Adw, "ToolbarView"):
    Adw.ToolbarView = _ToolbarViewShim
if _FORCE_COMPAT or not hasattr(Adw, "AlertDialog"):
    Adw.AlertDialog = _AlertDialogShim
if _FORCE_COMPAT or not hasattr(Adw, "ResponseAppearance"):
    Adw.ResponseAppearance = _ResponseAppearanceShim

# ─── Smooth mouse-wheel scrolling ────────────────────────────────────────────
# GTK4 moves a ScrolledWindow in one abrupt jump per wheel notch, which looks
# choppy. NexisScrolledWindow eases wheel scrolling toward its target over a
# few frames. Touchpads and other precise devices already scroll smoothly, so
# they are left to GTK. Every `Gtk.ScrolledWindow()` in the app becomes one.
_SCROLL_IDLE_MS = 220


def _mark_scrolling(widget):
    """Pause the always-running header animations while the user scrolls.

    Those infinite animations repaint the window every frame, which competes
    with scrolling. A CSS class on the window pauses them (see CSS); it is
    removed shortly after the last scroll event.
    """
    root = widget.get_root()
    if root is None or not hasattr(root, "add_css_class"):
        return
    root.add_css_class("nexis-scrolling")
    previous = getattr(root, "_nexis_scroll_timer", 0)
    if previous:
        GLib.source_remove(previous)

    def resume():
        root._nexis_scroll_timer = 0
        root.remove_css_class("nexis-scrolling")
        return GLib.SOURCE_REMOVE
    root._nexis_scroll_timer = GLib.timeout_add(_SCROLL_IDLE_MS, resume)


class NexisScrolledWindow(Gtk.ScrolledWindow):
    _EASE_SECONDS = 0.065         # time constant of the ease-out (smaller = snappier)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._smooth_target = None
        self._smooth_set = None
        self._smooth_tick_id = 0
        self._smooth_clock = None
        controller = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL)
        controller.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        controller.connect("scroll", self._on_wheel)
        self.add_controller(controller)

    def _inner_scroller_wants(self, controller, direction):
        """True if a nested ScrolledWindow under the pointer can take this scroll."""
        try:
            native = self.get_native()
            device = controller.get_current_event_device()
            if native is None or device is None:
                return False
            # GTK4 scroll events carry no coordinates, so ask the seat's logical
            # pointer (the event's own device is the physical one and has none).
            surface, sx, sy = device.get_seat().get_pointer().get_surface_at_position()
            if surface is None or surface is not native.get_surface():
                return False
            tx, ty = native.get_surface_transform()
            gi.require_version("Graphene", "1.0")
            from gi.repository import Graphene
            found, point = native.compute_point(self, Graphene.Point().init(sx - tx, sy - ty))
            if not found:
                return False
            widget = self.pick(point.x, point.y, Gtk.PickFlags.DEFAULT)
            while widget is not None and widget is not self:
                if isinstance(widget, Gtk.ScrolledWindow):
                    adj = widget.get_vadjustment()
                    room = adj.get_upper() - adj.get_page_size() - adj.get_lower()
                    value = adj.get_value() - adj.get_lower()
                    if room > 1 and ((direction > 0 and value < room - 0.5)
                                     or (direction < 0 and value > 0.5)):
                        return True
                widget = widget.get_parent()
        except Exception:
            return False
        return False

    def _on_wheel(self, controller, dx, dy):
        adj = self.get_vadjustment()
        lower = adj.get_lower()
        top = adj.get_upper() - adj.get_page_size()
        if top - lower <= 1 or dy == 0:
            return False                       # nothing to scroll here
        _mark_scrolling(self)
        try:
            is_wheel = controller.get_unit() == Gdk.ScrollUnit.WHEEL
        except AttributeError:
            is_wheel = False
        if not is_wheel:
            return False                       # touchpad etc.: GTK already smooths it
        if self._inner_scroller_wants(controller, dy):
            return False                       # a nested scroller handles this one
        animating = self._smooth_tick_id != 0
        base = self._smooth_target if (animating and self._smooth_target is not None) \
            else adj.get_value()
        if not animating and ((dy > 0 and base >= top - 0.5) or (dy < 0 and base <= lower + 0.5)):
            return False                       # at an edge: let an outer scroller continue
        step = max(adj.get_page_size(), 1.0) ** (2.0 / 3.0)    # same notch size GTK uses
        self._smooth_target = max(lower, min(top, base + dy * step))
        if not animating:
            self._smooth_set = adj.get_value()
            self._smooth_clock = None
            self._smooth_tick_id = self.add_tick_callback(self._smooth_tick)
        return True

    def _smooth_tick(self, widget, frame_clock):
        import math
        adj = self.get_vadjustment()
        now = frame_clock.get_frame_time() / 1_000_000.0
        dt = 0.016 if self._smooth_clock is None else min(max(now - self._smooth_clock, 0.0), 0.05)
        self._smooth_clock = now
        value = adj.get_value()
        if self._smooth_set is not None and abs(value - self._smooth_set) > 1.5:
            return self._smooth_stop()         # moved by something else (scrollbar, keys, code)
        target = self._smooth_target
        if target is None:
            return self._smooth_stop()
        remaining = target - value
        if abs(remaining) < 0.5:
            adj.set_value(target)
            return self._smooth_stop()
        new_value = value + remaining * (1.0 - math.exp(-dt / self._EASE_SECONDS))
        adj.set_value(new_value)
        self._smooth_set = adj.get_value()
        _mark_scrolling(self)
        return GLib.SOURCE_CONTINUE

    def _smooth_stop(self):
        self._smooth_tick_id = 0
        self._smooth_target = None
        self._smooth_set = None
        return GLib.SOURCE_REMOVE


Gtk.ScrolledWindow = NexisScrolledWindow      # all later Gtk.ScrolledWindow() calls get smooth scrolling


# ─── App categories (used by the sidebar "Apps" sub-menu + grid filter) ──────
APP_CATEGORIES = [
    {"id": "gaming",        "icon": "🎮", "name": "Gaming"},
    {"id": "windows",       "icon": "🪟", "name": "Windows Apps"},
    {"id": "entertainment", "icon": "🎬", "name": "Entertainment"},
    {"id": "productivity",  "icon": "🧠", "name": "Productivity"},
    {"id": "browsers",      "icon": "🌐", "name": "Browsers"},
    {"id": "tools",         "icon": "🛠️", "name": "Tools"},
    {"id": "communication", "icon": "💬", "name": "Communication"},
    {"id": "development",   "icon": "👨‍💻", "name": "Development"},
    {"id": "media",         "icon": "🎞️", "name": "Media"},
]
APP_CATEGORY_NAMES = {c["id"]: c["name"] for c in APP_CATEGORIES}

# ─── App data ────────────────────────────────────────────────────────────────
APPS = [
    # ── Entertainment ──────────────────────────────────────────────────────
    {"name": "Discord",      "pkg": "discord",                "icon": "🎮", "desc": "Voice, video & text chat for communities",     "update_cmd": "yay -S discord --noconfirm --sudoflags '-A'",                "category": "gaming"},
    {"name": "Steam",        "pkg": "steam",                  "icon": "🕹️", "desc": "Valve's game store and launcher",              "update_cmd": "yay -S steam --noconfirm --sudoflags '-A'",                  "category": "gaming"},
    {"name": "Spotify",      "pkg": "spotify",                "icon": "🎵", "desc": "Music streaming — millions of songs",          "update_cmd": "yay -S spotify --noconfirm --sudoflags '-A'",                "category": "entertainment"},
    {"name": "VLC",          "pkg": "vlc",                    "icon": "🎬", "desc": "Universal media player for any format",        "update_cmd": "sudo pacman -S vlc --noconfirm",            "category": "entertainment"},
    {"name": "Kodi",         "pkg": "kodi",                   "icon": "📺", "desc": "Home theater software & media center",         "update_cmd": "sudo pacman -S kodi --noconfirm",                            "category": "entertainment"},
    {"name": "Stremio",      "pkg": "stremio",                "icon": "🍿", "desc": "Stream and organize movies & shows",           "update_cmd": "yay -S stremio --noconfirm --sudoflags '-A'",                "category": "entertainment"},

    # ── Productivity ───────────────────────────────────────────────────────
    {"name": "VS Code",      "pkg": "visual-studio-code-bin", "icon": "💻", "desc": "Microsoft's popular code editor",              "update_cmd": "yay -S visual-studio-code-bin --noconfirm --sudoflags '-A'", "category": "productivity"},
    {"name": "Obsidian",     "pkg": "obsidian",               "icon": "📔", "desc": "Markdown-based personal knowledge base",       "update_cmd": "yay -S obsidian --noconfirm --sudoflags '-A'",               "category": "productivity"},
    {"name": "LibreOffice",  "pkg": "libreoffice-fresh",      "icon": "📝", "desc": "Full office suite — docs, sheets, slides",     "update_cmd": "sudo pacman -S libreoffice-fresh --noconfirm",               "category": "productivity"},
    {"name": "GIMP",         "pkg": "gimp",                   "icon": "🖌️", "desc": "Advanced image editor & photo retouching",     "update_cmd": "sudo pacman -S gimp --noconfirm",                            "category": "productivity"},
    {"name": "Inkscape",     "pkg": "inkscape",               "icon": "✏️", "desc": "Vector graphics editor",                       "update_cmd": "sudo pacman -S inkscape --noconfirm",                        "category": "productivity"},
    {"name": "Blender",      "pkg": "blender",                "icon": "🧊", "desc": "3D modeling, animation & rendering suite",     "update_cmd": "sudo pacman -S blender --noconfirm",                         "category": "productivity"},

    # ── Browsers ────────────────────────────────────────────────────────────
    {"name": "Firefox",      "pkg": "firefox",                "icon": "🦊", "desc": "Fast, open-source web browser by Mozilla",     "update_cmd": "sudo pacman -S firefox --noconfirm",                         "category": "browsers"},
    {"name": "Brave",        "pkg": "brave-bin",              "icon": "🦁", "desc": "Privacy-focused Chromium-based browser",       "update_cmd": "yay -S brave-bin --noconfirm --sudoflags '-A'",              "category": "browsers"},
    {"name": "Chromium",     "pkg": "chromium",               "icon": "🌐", "desc": "Open-source base of Google Chrome",            "update_cmd": "sudo pacman -S chromium --noconfirm",                        "category": "browsers"},
    {"name": "Vivaldi",      "pkg": "vivaldi",                "icon": "🎨", "desc": "Highly customizable Chromium-based browser",   "update_cmd": "sudo pacman -S vivaldi --noconfirm",                         "category": "browsers"},
    {"name": "Opera",        "pkg": "opera",                  "icon": "🅾️", "desc": "Feature-rich browser with built-in VPN",       "update_cmd": "yay -S opera --noconfirm --sudoflags '-A'",                  "category": "browsers"},

    # ── Tools ───────────────────────────────────────────────────────────────
    {"name": "Timeshift",    "pkg": "timeshift",              "icon": "🕒", "desc": "System snapshot & restore tool",               "update_cmd": "sudo pacman -S timeshift --noconfirm",                       "category": "tools"},
    {"name": "GParted",      "pkg": "gparted",                "icon": "💿", "desc": "Partition editor for disks",                   "update_cmd": "sudo pacman -S gparted --noconfirm",                         "category": "tools"},
    {"name": "HardInfo",     "pkg": "hardinfo2",              "icon": "📊", "desc": "System information & benchmarks",              "update_cmd": "yay -S hardinfo2 --noconfirm --sudoflags '-A'",              "category": "tools"},
    {"name": "Neofetch",     "pkg": "neofetch",               "icon": "🐧", "desc": "System info fetch tool for the terminal",      "update_cmd": "sudo pacman -S neofetch --noconfirm",                        "category": "tools"},
    {"name": "Stacer",       "pkg": "stacer",                 "icon": "🧹", "desc": "System optimizer & monitoring GUI",            "update_cmd": "yay -S stacer --noconfirm --sudoflags '-A'",                 "category": "tools"},
    {"name": "Flatpak",      "pkg": "flatpak",                "icon": "📦", "desc": "Universal Linux app packaging & sandboxing",   "update_cmd": "sudo pacman -S flatpak --noconfirm",                         "category": "tools"},
    {"name": "htop",         "pkg": "htop",                   "icon": "📈", "desc": "Interactive process & resource monitor",       "update_cmd": "sudo pacman -S htop --noconfirm",                            "category": "tools"},
    {"name": "btop",         "pkg": "btop",                   "icon": "📉", "desc": "Modern resource monitor with a slick UI",      "update_cmd": "sudo pacman -S btop --noconfirm",                            "category": "tools"},
    {"name": "OpenRGB",      "pkg": "openrgb",                "icon": "🌈", "desc": "Control RGB lighting for any hardware",        "update_cmd": "yay -S openrgb --noconfirm --sudoflags '-A'",                "category": "tools"},
    {"name": "EasyEffects",  "pkg": "easyeffects",            "icon": "🎚️", "desc": "Audio effects & equalizer for PipeWire",       "update_cmd": "sudo pacman -S easyeffects --noconfirm",                     "category": "tools"},

    # ── Communication ──────────────────────────────────────────────────────
    {"name": "Telegram",     "pkg": "telegram-desktop",       "icon": "✈️", "desc": "Fast, secure messaging app",                   "update_cmd": "sudo pacman -S telegram-desktop --noconfirm",                "category": "communication"},
    {"name": "Signal",       "pkg": "signal-desktop",         "icon": "🔒", "desc": "Private, encrypted messaging",                 "update_cmd": "yay -S signal-desktop --noconfirm --sudoflags '-A'",         "category": "communication"},
    {"name": "Slack",        "pkg": "slack-desktop",          "icon": "💼", "desc": "Team chat & collaboration",                    "update_cmd": "yay -S slack-desktop --noconfirm --sudoflags '-A'",          "category": "communication"},
    {"name": "Zoom",         "pkg": "zoom",                   "icon": "📹", "desc": "Video conferencing & meetings",                "update_cmd": "yay -S zoom --noconfirm --sudoflags '-A'",                   "category": "communication"},
    {"name": "Element",      "pkg": "element-desktop",        "icon": "🧩", "desc": "Secure Matrix protocol messenger",             "update_cmd": "yay -S element-desktop --noconfirm --sudoflags '-A'",        "category": "communication"},

    # ── Development ─────────────────────────────────────────────────────────
    {"name": "Docker",       "pkg": "docker",                 "icon": "🐳", "desc": "Container platform for building & running apps", "update_cmd": "sudo pacman -S docker --noconfirm",                        "category": "development"},
    {"name": "Node.js",      "pkg": "nodejs",                 "icon": "🟩", "desc": "JavaScript runtime built on V8",               "update_cmd": "sudo pacman -S nodejs npm --noconfirm",                      "category": "development"},
    {"name": "Python",       "pkg": "python",                 "icon": "🐍", "desc": "Python programming language",                  "update_cmd": "sudo pacman -S python python-pip --noconfirm",               "category": "development"},
    {"name": "Rust",         "pkg": "rust",                   "icon": "🦀", "desc": "Rust programming language & Cargo toolchain",  "update_cmd": "sudo pacman -S rust --noconfirm",                            "category": "development"},
    {"name": "Go",           "pkg": "go",                     "icon": "🐹", "desc": "Go programming language",                      "update_cmd": "sudo pacman -S go --noconfirm",                              "category": "development"},
    {"name": "PostgreSQL",   "pkg": "postgresql",             "icon": "🐘", "desc": "Advanced open-source relational database",     "update_cmd": "sudo pacman -S postgresql --noconfirm",                      "category": "development"},
    {"name": "MySQL",        "pkg": "mariadb",                "icon": "🗄️", "desc": "Popular open-source relational database",      "update_cmd": "sudo pacman -S mariadb --noconfirm",                         "category": "development"},
    {"name": "Redis",        "pkg": "redis",                  "icon": "🧱", "desc": "In-memory key-value data store",               "update_cmd": "sudo pacman -S redis --noconfirm",                           "category": "development"},
    {"name": "Jenkins",      "pkg": "jenkins",                "icon": "⚙️", "desc": "Automation server for CI/CD pipelines",        "update_cmd": "yay -S jenkins --noconfirm --sudoflags '-A'",                "category": "development"},

    # ── Media ────────────────────────────────────────────────────────────────
    {"name": "Kdenlive",     "pkg": "kdenlive",               "icon": "🎞️", "desc": "Non-linear video editor",                      "update_cmd": "sudo pacman -S kdenlive --noconfirm",                        "category": "media"},
    {"name": "OBS Studio",   "pkg": "obs-studio",             "icon": "📡", "desc": "Recording & live streaming software",          "update_cmd": "sudo pacman -S obs-studio --noconfirm",                      "category": "media"},
    {"name": "Audacity",     "pkg": "audacity",               "icon": "🎙️", "desc": "Multi-track audio editor & recorder",          "update_cmd": "sudo pacman -S audacity --noconfirm",                        "category": "media"},
    {"name": "HandBrake",    "pkg": "handbrake",              "icon": "🎥", "desc": "Video transcoder & compressor",                "update_cmd": "sudo pacman -S handbrake --noconfirm",                       "category": "media"},
    {"name": "MKVToolNix",   "pkg": "mkvtoolnix-gui",         "icon": "🧰", "desc": "Tools to create & edit MKV files",             "update_cmd": "sudo pacman -S mkvtoolnix-gui --noconfirm",                  "category": "media"},
]

GAMING_APPS = [
    {"name": "Lutris",             "pkg": "lutris",                    "icon": "🏆", "desc": "Open gaming platform for Linux",             "update_cmd": "sudo pacman -S lutris --noconfirm",                            "category": "gaming"},
    {"name": "Heroic Launcher",    "pkg": "heroic-games-launcher-bin", "icon": "⚡", "desc": "Epic, GOG & Amazon games launcher",          "update_cmd": "yay -S heroic-games-launcher-bin --noconfirm --sudoflags '-A'", "category": "gaming"},
    {"name": "Wine",               "pkg": "wine",                      "icon": "🍷", "desc": "Run Windows applications on Linux",          "update_cmd": "sudo pacman -S wine --noconfirm",                              "category": "gaming"},
    {"name": "ProtonUp-Qt",        "pkg": "protonup-qt",               "icon": "🐧", "desc": "Manage Proton-GE and Wine-GE versions",      "update_cmd": "yay -S protonup-qt --noconfirm --sudoflags '-A'",              "category": "gaming"},
    {"name": "SteamTinkerLaunch",  "pkg": "steamtinkerlaunch",         "icon": "🛠️", "desc": "Advanced per-game launch options for Steam", "update_cmd": "yay -S steamtinkerlaunch --noconfirm --sudoflags '-A'",        "category": "gaming"},
    {"name": "MangoHud",           "pkg": "mangohud",                  "icon": "📊", "desc": "In-game FPS & performance overlay",          "update_cmd": "sudo pacman -S mangohud --noconfirm",                          "category": "gaming"},
    {"name": "Gamemode",           "pkg": "gamemode",                  "icon": "🚀", "desc": "Optimize system performance for gaming",     "update_cmd": "sudo pacman -S gamemode --noconfirm",                          "category": "gaming"},
]

# ─── GPU drivers ─────────────────────────────────────────────────────────────
DRIVERS = [
    {
        "name": "NVIDIA (CachyOS profile)",
        "icon": "🟢",
        "vendor": "nvidia",
        "desc": "CachyOS matches the supported NVIDIA profile to this GPU model.",
    },
    {
        "name": "AMD (open-source)",
        "icon": "🔴",
        "vendor": "amd",
        "desc": "CachyOS selects the AMD graphics, Vulkan, firmware, and media packages.",
    },
    {
        "name": "Intel (open-source)",
        "icon": "🔵",
        "vendor": "intel",
        "desc": "CachyOS selects Intel graphics and generation-appropriate media packages.",
    },
]

# ─── Useful tools for beginners ──────────────────────────────────────────────
TOOLS = [
    {"name": "Timeshift", "pkg": "timeshift", "icon": "🕒", "category": "tools"},
    {"name": "GParted",   "pkg": "gparted",   "icon": "💿", "category": "tools"},
    {"name": "HardInfo",  "pkg": "hardinfo2", "icon": "📊", "category": "tools"},
    {"name": "Neofetch",  "pkg": "neofetch",  "icon": "🐧", "category": "tools"},
    {"name": "Stacer",    "pkg": "stacer",    "icon": "🧹", "category": "tools"},
    {"name": "Flatpak",   "pkg": "flatpak",   "icon": "📦", "category": "tools"},
]

# ─── App icon URLs (cached locally at ~/.cache/nexis/icons/) ─────────────────
# Source: Flathub CDN — reliable PNG, no SVG issues, no 403s.
# Format: https://dl.flathub.org/media/{reverse.domain}/{size}x{size}/icon.png
# Fallback: official GitHub release assets (PNG only).
APP_ICON_URLS = {
    # ── Main apps ──────────────────────────────────────────────────────────────
    "discord":
        "https://w7.pngwing.com/pngs/1023/637/png-transparent-discord-hd-logo.png",
    "steam":
        "https://w7.pngwing.com/pngs/186/621/png-transparent-steam-logo-illustration-playerunknown-s-battlegrounds-steam-logo-video-game-computer-icons-steam-logo-icon-miscellaneous-scalable-vector-graphics-steam-machine.png",
    "brave-bin":
        "https://w7.pngwing.com/pngs/727/501/png-transparent-brave-browser.png",
    "vlc":
        "https://w7.pngwing.com/pngs/139/153/png-transparent-vlc-media-player-computer-icons-others-orange-media-media-player.png",
    "spotify":
        "https://w7.pngwing.com/pngs/420/432/png-transparent-spotify-logo-spotify-computer-icons-podcast-music-apps-miscellaneous-angle-logo.png",
    "visual-studio-code-bin":
        "https://w7.pngwing.com/pngs/512/824/png-transparent-visual-studio-code-hd-logo.png",
    "firefox":
        "https://w7.pngwing.com/pngs/865/622/png-transparent-firefox-mozilla-foundation-web-browser-add-on-firefox-orange-logo-computer-wallpaper.png",
    "obsidian":
        "https://w7.pngwing.com/pngs/428/777/png-transparent-obsidian-macos-bigsur-icon.png",
    "openrgb":
        "https://user-images.githubusercontent.com/10430358/116797687-45a59900-aa9d-11eb-8a67-d7199b799693.png",
    "easyeffects":
        "https://dl.flathub.org/media/com/github/wwmm/easyeffects/128x128/icon.png",
    # ── Gaming ─────────────────────────────────────────────────────────────────
    "lutris":
        "https://linux-gaming.kwindu.eu/images/5/51/Lutris_icon.png",
    "heroic-games-launcher-bin":
        "https://img.utdstc.com/icon/fe3/a54/fe3a54052989252ccc96b66b1633c286209a169c57f9e24275bf109179440991:600",
    "wine":
        "https://raw.githubusercontent.com/wine-mirror/wine/master/dlls/user32/resources/oic_winlogo.ico",
    "protonup-qt":
        "https://dl.flathub.org/media/net/davidotek/pupgui2/128x128/icon.png",
    "mangohud":
        "https://raw.githubusercontent.com/flightlessmango/MangoHud/master/assets/mangohud_icon_256.png",
    "gamemode":
        "https://dl.flathub.org/media/io/github/FeralInteractive/gamemode/128x128/icon.png",
    # ── Tools ──────────────────────────────────────────────────────────────────
    "timeshift":
        "https://dl.flathub.org/media/org/gnome/Timeshift/128x128/icon.png",
    "gparted":
        "https://dl.flathub.org/media/org/gnome/GParted/128x128/icon.png",
    "hardinfo2":
        "https://raw.githubusercontent.com/hardinfo2/hardinfo2/main/data/pixmaps/hardinfo2.png",
    "neofetch":
        "https://dl.flathub.org/media/org/kde/neofetch/128x128/icon.png",
    "stacer":
        "https://dl.flathub.org/media/com/oguzhaninan/Stacer/128x128/icon.png",
    "flatpak":
        "https://dl.flathub.org/media/io/github/flatpak/flatpak/128x128/icon.png",
}
ICON_CACHE_DIR = os.path.expanduser("~/.cache/nexis/icons")
SERVICES = [
    {"name": "NetworkManager", "unit": "NetworkManager",  "icon": "🌐", "desc": "Internet connectivity"},
    {"name": "Bluetooth",      "unit": "bluetooth",       "icon": "📶", "desc": "Bluetooth devices"},
    {"name": "CUPS",           "unit": "cups",            "icon": "🖨️", "desc": "Printer support"},
    {"name": "SSH Daemon",     "unit": "sshd",             "icon": "🔐", "desc": "Remote SSH access"},
    {"name": "Reflector",      "unit": "reflector",        "icon": "🪞", "desc": "Mirror list updater"},
]

# ══════════════════════════════════════════════════════════════════════════
#  ALL_FIXES — every one-click fix and diagnostic chain in the whole app,
#  grouped by category. This is now the single source of truth.
#
#  The legacy names below it (FIXES, COMMON_FIXES, SCREEN_FIXES, POWER_FIXES,
#  WIFI_FIX_STEPS, BT_FIX_STEPS) are rebuilt FROM this dict so every existing
#  card / advanced-fix builder elsewhere in the file keeps working untouched.
# ══════════════════════════════════════════════════════════════════════════
ALL_FIXES = {

    # ── Networking ──────────────────────────────────────────────────────────
    "bluetooth": {
        "name": "Fix Bluetooth",
        "icon": "📶",
        "desc": "Enable service & unblock rfkill",
        "cmds": [
            "sudo systemctl enable --now bluetooth",
            "sudo rfkill unblock bluetooth",
            "sudo systemctl restart bluetooth",
        ],
    },
    "wifi": {
        "name": "Fix Wi-Fi",
        "icon": "📡",
        "desc": "Restart NetworkManager & unblock rfkill",
        "cmds": [
            "sudo systemctl restart NetworkManager",
            "sudo rfkill unblock wifi",
            "sudo systemctl enable NetworkManager",
        ],
    },

    # ── Maintenance ──────────────────────────────────────────────────────────
    "clean_cache": {
        "name": "Clean Cache",
        "icon": "🧹",
        "desc": "Remove old package cache",
        "cmds": ["command yay -Sc --sudoflags '-A'"],
    },
    "full_update": {
        "name": "Full System Update",
        "icon": "🔄",
        "desc": "Update all packages via yay",
        "cmds": ["yay -Syu --noconfirm --sudoflags '-A'"],
    },
    "advanced_cleanup": {
        "name": "Advanced Cleanup",
        "icon": "🧽",
        "desc": "Cache, orphans, journal logs & thumbnails",
        "cmds": [
            "sudo pacman -Sc",
            "sudo pacman -Rns --noconfirm $(pacman -Qdtq) 2>/dev/null || echo 'No orphan packages to remove'",
            "command yay -Sc --sudoflags '-A'",
            "sudo journalctl --vacuum-size=100M",
            "rm -rf ~/.cache/thumbnails/* 2>/dev/null || true",
            "echo 'Advanced cleanup complete.'",
        ],
    },

    # ── Sound ────────────────────────────────────────────────────────────────
    "no_sound": {
        "name": "Fix: No Sound",
        "icon": "🔊",
        "desc": "Restart PipeWire/PulseAudio & install missing audio packages",
        "cmds": [
            "sudo pacman -S --needed --noconfirm pipewire pipewire-pulse pipewire-alsa wireplumber 2>/dev/null || true",
            "systemctl --user restart pipewire pipewire-pulse wireplumber 2>/dev/null || pulseaudio --kill && pulseaudio --start",
            "echo 'Audio restarted.'",
        ],
    },
    "sound_stuttering": {
        "name": "Advanced Audio Problems Diagnosing And Fixing",
        "icon": "🎧",
        "desc": "Buffer tuning, power-save fix, firmware & XRUN check — pauses for an ASUS-only step",
        "needs_reboot": True,
        # Steps 1-5 run automatically in sequence. Step 6 (ASUS IRQ MSI) is
        # NOT in this list — _on_fix intercepts after step 5 and shows a
        # full-screen warning overlay before ever running the ASUS command.
        "cmds": [
            # Step 1 — PipeWire buffer tuning
            "echo '=== Step 1/5: PipeWire buffer (fixes CachyOS low-latency crackling) ===' && "
            "sudo mkdir -p /etc/pipewire/pipewire.conf.d && "
            "sudo tee /etc/pipewire/pipewire.conf.d/99-buffer.conf > /dev/null << 'EOF'\n"
            "context.properties = {\n"
            "    default.clock.quantum = 1024\n"
            "    default.clock.min-quantum = 512\n"
            "    default.clock.max-quantum = 2048\n"
            "}\n"
            "EOF\n"
            "echo '  buffer config written to /etc/pipewire/pipewire.conf.d/99-buffer.conf'",

            # Step 2 — Power-save check (reads actual value, doesn't guess)
            "echo '=== Step 2/5: Audio card power-save (main cause on Intel HDA) ===' && "
            "CARD=$(cat /proc/asound/cards 2>/dev/null | head -2); "
            "echo \"  detected card: $CARD\"; "
            "PS=$(cat /sys/module/snd_hda_intel/parameters/power_save 2>/dev/null || echo n/a); "
            "echo \"  current power_save value: $PS\"; "
            "if [ \"$PS\" != \"n/a\" ] && [ \"$PS\" != \"0\" ]; then "
            "  echo 'options snd_hda_intel power_save=0' | sudo tee /etc/modprobe.d/audio.conf > /dev/null; "
            "  echo '  power_save disabled -> /etc/modprobe.d/audio.conf'; "
            "  touch /tmp/nexis-need-initramfs; "
            "else "
            "  echo '  power_save already 0 or not applicable — skipping'; "
            "fi",

            # Step 3 — Firmware
            "echo '=== Step 3/5: Updating firmware (Intel audio needs sof-firmware) ===' && "
            "sudo pacman -S --needed --noconfirm linux-firmware sof-firmware 2>/dev/null || true",

            # Step 4 — Bootloader-aware initramfs rebuild (fixes the Limine/mkinitcpio error)
            "echo '=== Step 4/5: Rebuilding initramfs (only if power_save changed) ===' && "
            "if [ -f /tmp/nexis-need-initramfs ]; then "
            "  rm -f /tmp/nexis-need-initramfs; "
            "  if command -v limine-mkinitcpio > /dev/null 2>&1; then "
            "    echo '  Limine bootloader detected — using limine-mkinitcpio'; "
            "    sudo limine-mkinitcpio; "
            "  elif [ -d /boot/limine ] || [ -f /boot/limine.conf ] || command -v limine-update > /dev/null 2>&1; then "
            "    echo '  Limine bootloader detected — using limine-update'; "
            "    sudo mkinitcpio -P 2>/dev/null; "
            "    sudo limine-update; "
            "  else "
            "    echo '  GRUB/systemd-boot detected — using mkinitcpio -P'; "
            "    sudo mkinitcpio -P; "
            "  fi; "
            "  echo '  initramfs rebuilt — a REBOOT is required for this to take effect'; "
            "else "
            "  echo '  no modprobe change made — reboot not required'; "
            "fi",

            # Step 5 — Restart services + XRUN check
            "echo '=== Step 5/5: Restarting audio services & checking XRUNs ===' && "
            "systemctl --user restart pipewire pipewire-pulse wireplumber 2>/dev/null || true; "
            "sleep 1; "
            "systemctl --user is-active wireplumber > /dev/null 2>&1 && "
            "  echo '  wireplumber: active' || echo '  wireplumber: NOT active — check manually'; "
            "if command -v pw-top > /dev/null; then "
            "  timeout 3 pw-top -b 2>/dev/null | tail -15 || echo '  (pw-top sample skipped)'; "
            "  echo '  tip: run  pw-top  manually while playing audio — rising XRUNS means the issue persists'; "
            "else "
            "  echo '  pw-top not found — install pipewire-tools for live XRUN monitoring'; "
            "fi",
        ],
        # The ASUS-only tail step — held separately, never auto-run.
        # _on_fix shows a full-screen overlay before this is appended and executed.
        "asus_step": (
            "echo '=== Step 6/6: ASUS IRQ MSI toggle ===' && "
            "CURRENT=$(cat /sys/module/snd_hda_intel/parameters/enable_msi 2>/dev/null || echo n/a); "
            "echo \"  current enable_msi value: $CURRENT\"; "
            "if [ \"$CURRENT\" = \"1\" ] || [ \"$CURRENT\" = \"Y\" ]; then NEWVAL=0; else NEWVAL=1; fi; "
            "echo \"options snd_hda_intel enable_msi=$NEWVAL\" | sudo tee -a /etc/modprobe.d/audio.conf > /dev/null; "
            "echo \"  set enable_msi=$NEWVAL -> /etc/modprobe.d/audio.conf\"; "
            "if command -v limine-mkinitcpio > /dev/null 2>&1; then "
            "  sudo limine-mkinitcpio; "
            "elif [ -d /boot/limine ] || [ -f /boot/limine.conf ] || command -v limine-update > /dev/null 2>&1; then "
            "  sudo mkinitcpio -P 2>/dev/null; sudo limine-update; "
            "else "
            "  sudo mkinitcpio -P; "
            "fi; "
            "echo '  initramfs rebuilt — REBOOT required for this to take effect'; "
            "echo ''; "
            "echo '=== If audio does not improve after reboot, run this fix again to try the opposite value. ==='"
        ),
    },

    # ── Boot / time / printer ────────────────────────────────────────────────
    "boot_issues": {
        "name": "Fix: Boot Issues",
        "icon": "🔁",
        "desc": "Rebuild initramfs with mkinitcpio -P",
        "cmds": [
            "sudo mkinitcpio -P",
            "echo 'initramfs rebuilt — reboot to apply.'",
        ],
    },
    "wrong_clock": {
        "name": "Fix: Wrong Clock/Time",
        "icon": "🕒",
        "desc": "Enable NTP time sync via systemd-timesyncd",
        "cmds": [
            "sudo timedatectl set-ntp true",
            "sudo systemctl enable --now systemd-timesyncd",
            "timedatectl status",
        ],
    },
    "printer": {
        "name": "Fix: Printer Not Working",
        "icon": "🖨️",
        "desc": "Install CUPS & enable printer service",
        "cmds": [
            "sudo pacman -S --needed --noconfirm cups cups-filters 2>/dev/null || true",
            "sudo systemctl enable --now cups",
            "echo 'CUPS running — visit http://localhost:631 to add your printer.'",
        ],
    },

    # ── Screen / NVIDIA ──────────────────────────────────────────────────────
    "nvidia_drm": {
        "name": "Enable NVIDIA DRM Modeset",
        "icon": "🟢",
        "desc": "Adds nvidia_drm.modeset=1 to GRUB — fixes black screen & Wayland",
        "cmds": [
            "sudo sed -i 's/GRUB_CMDLINE_LINUX_DEFAULT=\"/GRUB_CMDLINE_LINUX_DEFAULT=\"nvidia_drm.modeset=1 /' /etc/default/grub",
            "sudo grub-mkconfig -o /boot/grub/grub.cfg",
            "echo 'Done — reboot to apply.'",
        ],
    },
    "screen_tearing": {
        "name": "Fix Screen Tearing (picom)",
        "icon": "🖥️",
        "desc": "Install picom & apply vsync config for X11 tearing",
        "cmds": [
            "yay -S --needed --noconfirm picom --sudoflags '-A'",
            "mkdir -p ~/.config/picom",
            "echo 'backend = \"glx\"; vsync = true; glx-no-stencil = true;' > ~/.config/picom/picom.conf",
            "pkill picom 2>/dev/null; picom --daemon",
            "echo 'picom running with vsync — add to autostart for persistence.'",
        ],
    },
    "max_refresh_rate": {
        "name": "Set Max Refresh Rate",
        "icon": "⚡",
        "desc": "Detect connected displays and apply highest supported refresh rate",
        "cmds": [
            "xrandr --listmonitors",
            "for M in $(xrandr | grep ' connected' | awk '{print $1}'); do R=$(xrandr | grep -A1 \"^$M\" | tail -1 | awk '{print $1}'); xrandr --output \"$M\" --mode \"$R\" --rate $(xrandr | grep -A20 \"^$M\" | grep '*' | awk '{print $1}' | head -1 | grep -oP '[0-9]+\\.[0-9]+' | sort -n | tail -1) 2>/dev/null || true; done",
            "echo 'Refresh rate applied.'",
        ],
    },
    "secure_boot_warning": {
        "name": "NVIDIA Secure Boot Warning",
        "icon": "⚠️",
        "desc": "Check Secure Boot status — NVIDIA dkms needs it disabled",
        "cmds": [
            "mokutil --sb-state 2>/dev/null || echo 'mokutil not found'",
            "echo 'If Secure Boot is ENABLED, NVIDIA dkms modules will NOT load.'",
            "echo 'Disable Secure Boot in UEFI/BIOS settings before installing NVIDIA drivers.'",
        ],
    },

    # ── Power management ─────────────────────────────────────────────────────
    "tlp": {
        "name": "Install TLP (Battery)",
        "icon": "🔋",
        "desc": "Laptop battery optimizer — auto-tunes power settings",
        "cmds": [
            "sudo pacman -S --needed --noconfirm tlp tlp-rdw 2>/dev/null || true",
            "sudo systemctl enable --now tlp",
            "sudo systemctl enable --now NetworkManager-dispatcher",
            "echo 'TLP running.'",
        ],
    },
    "auto_cpufreq": {
        "name": "Install auto-cpufreq",
        "icon": "⚡",
        "desc": "Automatic CPU frequency & power optimizer",
        "cmds": [
            "yay -S --needed --noconfirm auto-cpufreq --sudoflags '-A'",
            "sudo auto-cpufreq --install",
            "echo 'auto-cpufreq installed and active.'",
        ],
    },

    # ── Advanced diagnostic chains (list-of-strings, not card dicts) ─────────
    "wifi_advanced": {
        "name": "Full Wi-Fi Diagnostic & Fix",
        "icon": "📡",
        "desc": "Checks hardware, restarts NetworkManager, unblocks rfkill,\nscans networks, and reports final status.",
        "steps": [
            "echo '--- Checking WiFi hardware ---'",
            "ip a | grep -E 'wlan|wlp' || echo 'No WiFi interface found'",
            "lspci | grep -i network || true",
            "echo '--- Checking NetworkManager status ---'",
            "systemctl status NetworkManager --no-pager || true",
            "echo '--- Restarting WiFi ---'",
            "sudo systemctl restart NetworkManager",
            "sudo nmcli radio wifi off && sleep 1 && sudo nmcli radio wifi on",
            "sudo rfkill unblock wifi",
            "sudo systemctl enable NetworkManager",
            "echo '--- Scanning for networks ---'",
            "nmcli dev wifi list || true",
            "echo '--- Final status ---'",
            "systemctl is-active NetworkManager && echo 'NetworkManager: OK' || echo 'NetworkManager: FAILED'",
            "rfkill list wifi",
        ],
    },
    "bluetooth_advanced": {
        "name": "Full Bluetooth Diagnostic & Fix",
        "icon": "🔵",
        "desc": "Checks hardware, reloads kernel modules, unblocks rfkill,\nrestarts service, and reports final status.",
        "steps": [
            "echo '--- Checking Bluetooth hardware ---'",
            "lsusb | grep -i bluetooth || echo 'No USB Bluetooth found'",
            "lspci | grep -i bluetooth || true",
            "echo '--- Checking Bluetooth service ---'",
            "systemctl status bluetooth --no-pager || true",
            "echo '--- Restarting Bluetooth ---'",
            "sudo systemctl restart bluetooth",
            "sudo modprobe -r btusb 2>/dev/null; sudo modprobe btusb",
            "sudo rfkill unblock bluetooth",
            "sudo systemctl enable bluetooth",
            "echo '--- Final status ---'",
            "systemctl is-active bluetooth && echo 'Bluetooth: OK' || echo 'Bluetooth: FAILED'",
            "rfkill list bluetooth",
            "lsmod | grep bluetooth | head -5",
        ],
    },
}

# ── Legacy list names — rebuilt from ALL_FIXES so every existing card /
#    section builder elsewhere in the file keeps working with zero changes.
# ── Quick fixes (sidebar cards) ─────────────────────────────────────────────
FIXES = [
    ALL_FIXES["bluetooth"],
    ALL_FIXES["wifi"],
    ALL_FIXES["clean_cache"],
    ALL_FIXES["full_update"],
    ALL_FIXES["advanced_cleanup"],
]

# ── SCREEN_FIXES — NVIDIA/display only, kept separate ───────────────────────
SCREEN_FIXES = [
    ALL_FIXES["nvidia_drm"],
    ALL_FIXES["screen_tearing"],
    ALL_FIXES["max_refresh_rate"],
    ALL_FIXES["secure_boot_warning"],
]

# ── Advanced System Fixing — all non-screen fixes in one place ───────────────
ADVANCED_SYSTEM_FIXES = [
    # Networking
    ALL_FIXES["bluetooth"],
    ALL_FIXES["wifi"],
    # Sound
    ALL_FIXES["no_sound"],
    ALL_FIXES["sound_stuttering"],
    # System
    ALL_FIXES["boot_issues"],
    ALL_FIXES["wrong_clock"],
    ALL_FIXES["printer"],
    # Maintenance
    ALL_FIXES["clean_cache"],
    ALL_FIXES["full_update"],
    ALL_FIXES["advanced_cleanup"],
    # Power
    ALL_FIXES["tlp"],
    ALL_FIXES["auto_cpufreq"],
]

# Legacy aliases kept for existing builders ───────────────────────────────────
COMMON_FIXES = [
    ALL_FIXES["no_sound"],
    ALL_FIXES["sound_stuttering"],
    ALL_FIXES["boot_issues"],
    ALL_FIXES["wrong_clock"],
    ALL_FIXES["printer"],
]

POWER_FIXES = [
    ALL_FIXES["tlp"],
    ALL_FIXES["auto_cpufreq"],
]

WIFI_FIX_STEPS = ALL_FIXES["wifi_advanced"]["steps"]
BT_FIX_STEPS   = ALL_FIXES["bluetooth_advanced"]["steps"]

# ─── Windows Apps (Wine / Proton) ────────────────────────────────────────────
WINDOWS_APPS = [
    {
        "name": "Wine + Winetricks",
        "pkg":  "wine",
        "icon": "🍷",
        "extra_pkgs": ["wine-ge-custom", "winetricks"],
        "desc": "Run Windows apps & games",
        "category": "windows",
    },
    {
        "name": "ProtonGE",
        "pkg":  "proton-ge-custom-bin",
        "icon": "⚗️",
        "extra_pkgs": [],
        "desc": "Enhanced Proton for Steam games",
        "category": "windows",
    },
    {
        "name": "Bottles",
        "pkg":  "bottles",
        "icon": "🫙",
        "extra_pkgs": [],
        "desc": "GUI manager for Windows software",
        "category": "windows",
    },
    {
        "name": "PlayOnLinux",
        "pkg":  "playonlinux",
        "icon": "🎰",
        "extra_pkgs": [],
        "desc": "Easy Wine front-end for games",
        "category": "windows",
    },
]

# ─── System File Integrity scan ──────────────────────────────────────────────
# Reinstalling these via pacman touches the kernel, C library, or init system —
# a bad reinstall (interrupted download, version mismatch) has much higher
# blast radius than an ordinary library, so the repair flow asks for an
# explicit extra confirmation before touching any package in this set.
CRITICAL_SYSTEM_PACKAGES = {
    "glibc", "linux", "linux-cachyos", "linux-lts", "linux-zen",
    "linux-hardened", "linux-firmware", "systemd", "pacman",
}

# ─── (SCREEN_FIXES, COMMON_FIXES, POWER_FIXES now built from ALL_FIXES above) ─

# ─── Package backup/restore ───────────────────────────────────────────────────
PKG_BACKUP_DEST  = os.path.expanduser("~/Desktop/packages.txt")
AUR_BACKUP_DEST  = os.path.expanduser("~/Desktop/aur-packages.txt")

# ─── ANSI strip ──────────────────────────────────────────────────────────────
_ANSI_RE = _re.compile(r"\x1b\[[0-9;]*[mGKHFJ]|\x1b\][^\x07]*\x07|\r")
def _strip_ansi(t: str) -> str:
    return _ANSI_RE.sub("", t)


def _pty_output_chunks(fd, process, *, poll_interval=0.04, post_exit_drain=1.0):
    """Yield PTY output without blocking when a descendant retains the slave.

    The direct child exit and PTY EOF are separate events. Continue draining
    ready output for a bounded grace period after child exit, then return so
    inherited slave descriptors cannot hold the GUI worker forever.
    """
    os.set_blocking(fd, False)
    eof = False
    exited_at = None
    while True:
        if not eof:
            ready, _, _ = select.select([fd], [], [], poll_interval)
            if ready:
                try:
                    chunk = os.read(fd, 4096)
                except BlockingIOError:
                    chunk = None
                except OSError:  # PTY masters report EIO after the slave closes.
                    chunk = b""
                if chunk == b"":
                    eof = True
                elif chunk:
                    yield chunk
        else:
            select.select([], [], [], poll_interval)

        if process.poll() is None:
            continue
        if exited_at is None:
            exited_at = time.monotonic()
        if eof or time.monotonic() - exited_at >= post_exit_drain:
            return


def _terminate_process_group(process, grace=2.0):
    """Stop a still-running command group after a PTY worker exception."""
    if process is None or process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=grace)

# ─── Error messages (user-friendly) ──────────────────────────────────────────
def _friendly(text: str) -> str:
    t = text.lower()
    if "permission denied" in t or "access denied" in t:
        return "⛔ Permission denied — make sure sudo is authenticated above."
    if "command not found" in t or "not found" in t:
        return "❓ Command not found — the package may not be installed."
    if "failed to connect" in t or "could not connect" in t:
        return "🌐 Network error — check your internet connection."
    if "no space left" in t:
        return "💾 Disk full — free up some space and try again."
    if "already installed" in t:
        return "✅ Already installed — nothing to do."
    if "error:" in t or "failed" in t:
        return f"❌ {text.strip()}"
    return text

# ─── CSS ─────────────────────────────────────────────────────────────────────
CSS = """
/* ══════════════════════════════════════════════════════════════════════════
   NEXIS design tokens
   Ground: graphite/charcoal, not navy — reads as a serious system tool.
   Signal: warm amber (#e8a54b) — a nod to classic amber terminal phosphor,
   used sparingly as the one accent that means "this needs you."
   Secondary: cool slate-cyan for informational/auth states.
   Status colors are muted, not neon — sage green / soft brick red.
   ══════════════════════════════════════════════════════════════════════════ */

/* Animations */
@keyframes pulse-glow {
  0%   { box-shadow: 0 0 0px  0px alpha(#e8a54b, 0.0); }
  50%  { box-shadow: 0 0 16px 5px alpha(#e8a54b, 0.28); }
  100% { box-shadow: 0 0 0px  0px alpha(#e8a54b, 0.0); }
}
@keyframes badge-pop {
  0%   { opacity: 0.6; }
  60%  { opacity: 1; }
  100% { opacity: 1; }
}
@keyframes slide-in-up {
  from { opacity: 0; margin-top: 16px; }
  to   { opacity: 1; margin-top: 0; }
}
@keyframes bounce-down {
  0%   { margin-top: 0px; opacity: 0.75; }
  50%  { margin-top: 3px; opacity: 1; }
  100% { margin-top: 0px; opacity: 0.75; }
}
@keyframes progress-shimmer {
  0%   { background-position: 0% 0%; }
  100% { background-position: 200% 0%; }
}
@keyframes cursor-blink {
  0%   { opacity: 1; }
  45%  { opacity: 1; }
  50%  { opacity: 0.15; }
  95%  { opacity: 0.15; }
  100% { opacity: 1; }
}
@keyframes wordmark-breathe {
  0%   { opacity: 0.82; }
  50%  { opacity: 1; }
  100% { opacity: 0.82; }
}
@keyframes header-ambient {
  0%   { background-position: 0% 0%; }
  35%  { background-position: 100% 35%; }
  70%  { background-position: 35% 100%; }
  100% { background-position: 0% 0%; }
}
@keyframes header-accent-flow {
  0%   { background-position: 0% 50%; opacity: 0.65; }
  50%  { background-position: 100% 50%; opacity: 1; }
  100% { background-position: 0% 50%; opacity: 0.65; }
}

/* Base */
window { background-color: #0d0f12; color: #e2e4e5; }

/* Header */
.nexis-headerbar {
  background: #101316;
  border-bottom: 1px solid alpha(#e8a54b, 0.16);
  box-shadow: none;
  min-height: 38px;
}
.nexis-header {
  background: linear-gradient(125deg, #101519 0%, #142329 22%, #20182b 47%, #281c22 70%, #121b20 100%);
  background-size: 250% 220%;
  animation: header-ambient 18s ease-in-out infinite;
  padding: 8px 24px 7px 24px;
  border-bottom: 1px solid alpha(#e8a54b, 0.20);
}
.nexis-header-accent {
  min-height: 2px;
  border-radius: 2px;
  background: linear-gradient(90deg, #5eb3c7 0%, #8c82cf 28%, #e8a54b 52%, #7fb069 76%, #5eb3c7 100%);
  background-size: 220% 100%;
  animation: header-accent-flow 7s ease-in-out infinite;
}
.nexis-wordmark {
  font-size: 30px; font-weight: 900; color: #eae7e1; letter-spacing: 5px;
  font-family: "JetBrains Mono","Fira Code","Hack","Monospace",monospace;
  animation: wordmark-breathe 3s ease-in-out infinite;
}
.nexis-tagline  { font-size: 9px;  font-weight: 700; color: #565c62; letter-spacing: 3px; margin-top: 2px; }
.nexis-version  { font-size: 9px;  color: #3a3f44; letter-spacing: 1px; font-family: monospace; }
/* Blinking cursor block after the wordmark — the signature terminal cue */
.nexis-cursor {
  font-size: 26px; font-weight: 400; color: #e8a54b;
  margin-left: 2px; animation: cursor-blink 1.1s steps(1) infinite;
}

/* sudo bar */
.sudo-bar        { background: #101316; border-bottom: 1px solid #1d2126; padding: 4px 22px; }
.sudo-bar-authed { background: #0e1512; border-bottom: 1px solid #223028; padding: 4px 22px; }
.sudo-label      { font-size: 11px; font-weight: 700; color: #5a6067; letter-spacing: 1px; }
.sudo-label-ok   { font-size: 11px; font-weight: 700; color: #7fb069; letter-spacing: 1px; }
.sudo-label-err  { font-size: 11px; font-weight: 700; color: #c65d5d; letter-spacing: 1px; }
.sudo-entry {
  background: #181c21; color: #e2e4e5;
  border-radius: 8px; border: 1px solid #2a2f36;
  font-family: monospace; font-size: 12px; min-width: 210px;
}
.sudo-entry:focus { border-color: #e8a54b; }
.sudo-entry:disabled { background: #14161a; color: #40454c; border-color: #1f2328; }
.sudo-btn {
  background: #e8a54b; color: #14161a;
  border-radius: 8px; font-weight: 800; font-size: 11px;
  padding: 6px 16px; letter-spacing: 1px;
}
.sudo-btn:hover    { background: #f0b566; }
.sudo-btn:disabled { background: #1f2328; color: #40454c; }
.sudo-badge-ok   { background: #10241a; color: #7fb069; border-radius: 20px; padding: 4px 14px; font-size: 11px; font-weight: 700; border: 1px solid #274a34; }

/* yay badge */
.badge-checking { background: #1a1e23; color: #5a6067; border-radius: 20px; padding: 5px 16px; font-size: 11px; font-weight: 700; letter-spacing: 1px; border: 1px solid #2a2f36; }
.badge-ok       { background: #10241a; color: #7fb069; border-radius: 20px; padding: 5px 16px; font-size: 11px; font-weight: 700; letter-spacing: 1px; border: 1px solid #274a34; animation: badge-pop 0.4s ease; }
.badge-fail     { background: #271414; color: #c65d5d; border-radius: 20px; padding: 5px 16px; font-size: 11px; font-weight: 700; letter-spacing: 1px; border: 1px solid #4a2626; animation: badge-pop 0.4s ease; }

/* yay missing banner */
.yay-missing-bar   { background: #1c1509; border-bottom: 1px solid #3a2c10; padding: 4px 22px; }
.yay-missing-label { font-size: 12px; font-weight: 700; color: #e8a54b; }
.yay-install-btn {
  background: #7a5220; color: #f5dcae;
  border-radius: 9px; font-weight: 800; font-size: 12px;
  padding: 7px 18px; letter-spacing: 1px; border: 1px solid #a06e28;
}
.yay-install-btn:hover    { background: #a06e28; }
.yay-install-btn:disabled { background: #201a0c; color: #5c4e30; }

/* ── Download progress banner (under header, shown during installs) ── */
.download-banner {
  background: linear-gradient(120deg, #12181a 0%, #14171f 55%, #171320 100%);
  border-bottom: 1px solid alpha(#7fb069, 0.28);
  padding: 12px 24px 14px 24px;
}
.download-banner-in { animation: slide-in-up 260ms cubic-bezier(0.22, 1, 0.36, 1) both; }
.download-banner-icon {
  font-size: 16px; color: #7fb069;
  animation: bounce-down 1.1s ease-in-out infinite;
}
.download-banner-title { font-size: 13px; font-weight: 800; color: #e2e4e5; letter-spacing: 0.3px; }
.download-banner-count  { font-size: 11px; font-weight: 700; color: #5eb3c7; letter-spacing: 1px; }
.download-progress {
  min-height: 9px; border-radius: 6px; margin-top: 2px;
}
.download-progress trough { background: #171a1e; border-radius: 6px; min-height: 9px; }
.download-progress progress {
  background-image: linear-gradient(90deg, #7fb069 0%, #5eb3c7 50%, #e8a54b 100%);
  border-radius: 6px; min-height: 9px;
  background-size: 200% 100%;
  animation: progress-shimmer 1.6s linear infinite;
}
.download-progress-indeterminate progress { min-width: 90px; }

/* ── Terminal toggle / wrapper ── */
.terminal-wrapper { transition: opacity 200ms ease; }
.term-toggle-btn {
  background: alpha(#3a3f46, 0.3); color: #5eb3c7;
  border-radius: 6px; font-size: 10px; font-weight: 700;
  padding: 2px 10px; border: 1px solid #2a2f36; letter-spacing: 0.5px;
}
.term-toggle-btn:hover { background: alpha(#5eb3c7, 0.16); color: #9ad0dd; }

/* Re-check button */
.check-btn {
  background: alpha(#e8a54b, 0.10); color: #e8a54b;
  border-radius: 10px; border: 1px solid alpha(#e8a54b, 0.30);
  font-size: 11px; font-weight: 700; padding: 5px 12px; letter-spacing: 1px;
}
.check-btn:hover { background: alpha(#e8a54b, 0.22); }
.nexis-header .check-btn {
  box-shadow: 0 0 9px alpha(#e8a54b, 0.28), 0 0 18px alpha(#5eb3c7, 0.10);
  transition: box-shadow 180ms ease, background 180ms ease;
}
.nexis-header .check-btn:hover {
  box-shadow: 0 0 12px alpha(#e8a54b, 0.56), 0 0 25px alpha(#5eb3c7, 0.30);
}

/* Batch install button */
.batch-btn {
  background: alpha(#5eb3c7, 0.12); color: #5eb3c7;
  border-radius: 10px; border: 1px solid alpha(#5eb3c7, 0.32);
  font-size: 11px; font-weight: 700; padding: 5px 14px; letter-spacing: 1px;
}
.batch-btn:hover    { background: alpha(#5eb3c7, 0.24); }
.batch-btn:disabled { background: alpha(#5eb3c7, 0.05); color: #384048; border-color: #262b30; }

/* Section headers */
.section-eyebrow { font-size: 9px; font-weight: 800; color: #3a3f46; letter-spacing: 4px; margin-bottom: 2px; }
.section-title   { font-size: 15px; font-weight: 700; color: #b8bcc2; }

/* Tab bar */
/* ── Sidebar navigation ── */
.sidebar {
  background: #0b0d10;
  border-right: 1px solid #1d2126;
  min-width: 190px;
  padding: 12px 8px;
}
/* ── Global search (fixed above sidebar nav list) ── */
.global-search-wrap {
  padding: 4px 4px 12px 4px;
  border-bottom: 1px solid #1d2126;
  margin-bottom: 6px;
}
.global-search-entry {
  background: linear-gradient(160deg, #181c21 0%, #131619 100%);
  color: #eceae4;
  border-radius: 12px;
  border: 1px solid #2a2f36;
  font-size: 12px; min-width: 170px;
  caret-color: #e8a54b;
  transition: border-color 150ms ease;
}
.global-search-entry:hover { border-color: #3a4046; }
.global-search-entry:focus {
  border-color: #e8a54b;
  box-shadow: 0 0 0 3px alpha(#e8a54b, 0.14), 0 0 16px alpha(#e8a54b, 0.16);
}
.global-search-popover contents {
  background: linear-gradient(165deg, #15181c 0%, #101215 100%);
  border: 1px solid #2a2f36;
  border-radius: 14px;
  padding: 7px;
  box-shadow: 0 12px 32px alpha(#000000, 0.45), 0 0 0 1px alpha(#e8a54b, 0.05);
}
.gsearch-result-row {
  background: transparent;
  border-radius: 10px;
  padding: 7px 9px;
  border: 1px solid transparent;
  border-left: 2px solid transparent;
  transition: background 120ms ease, border-color 120ms ease;
}
.gsearch-result-row:hover {
  background: linear-gradient(90deg, alpha(#e8a54b, 0.12) 0%, alpha(#5eb3c7, 0.05) 100%);
  border-left: 2px solid #e8a54b;
}
.gsearch-result-icon { font-size: 16px; }
.gsearch-result-name { font-size: 12px; font-weight: 700; color: #eceae4; }
.gsearch-result-meta { font-size: 10px; color: #5a6067; }

/* Category badges — each kind of result gets its own accent, not one flat color */
.gsearch-result-cat {
  font-size: 9px; font-weight: 800; letter-spacing: 1px;
  border-radius: 6px; padding: 2px 7px;
}
.gsearch-cat-app      { color: #5eb3c7; background: alpha(#5eb3c7, 0.14); }
.gsearch-cat-gaming   { color: #b98fd1; background: alpha(#b98fd1, 0.14); }
.gsearch-cat-windows  { color: #7c9fd1; background: alpha(#7c9fd1, 0.14); }
.gsearch-cat-tool     { color: #6bbf9e; background: alpha(#6bbf9e, 0.14); }
.gsearch-cat-driver   { color: #e8a54b; background: alpha(#e8a54b, 0.14); }
.gsearch-cat-service  { color: #7fb069; background: alpha(#7fb069, 0.14); }
.gsearch-cat-fix      { color: #c65d5d; background: alpha(#c65d5d, 0.14); }
.gsearch-cat-section  { color: #e2e4e5; background: alpha(#e2e4e5, 0.10); }
.gsearch-empty-label { font-size: 11px; color: #40454c; font-style: italic; padding: 10px; }
.sidebar-group-label {
  font-size: 9px; font-weight: 800; color: #363b41;
  letter-spacing: 3px; padding: 12px 12px 4px 12px;
}
.sidebar-btn {
  background: transparent; color: #5a6067;
  border-radius: 8px; border: none;
  font-size: 12px; font-weight: 600;
  padding: 8px 12px;
  min-width: 170px;
}
.sidebar-btn:hover  { background: alpha(#5eb3c7, 0.08); color: #a8adb4; }
.sidebar-btn-active {
  background: alpha(#e8a54b, 0.13);
  color: #e8a54b;
  font-weight: 800;
  border-left: 3px solid #e8a54b;
}
/* "Apps" section title — a plain non-clickable heading sitting above the
   category sub-menu (All / Gaming / Windows Apps / ...). Distinct from
   .sidebar-group-label (SYSTEM / TOOLS) which is smaller and dimmer; this
   one is meant to read like a real section name. */
.sidebar-section-title {
  font-size: 13px; font-weight: 800; color: #e2e4e5;
  padding: 10px 12px 2px 12px;
}
/* Category buttons nested under "Apps" — same button, indented and a touch
   smaller/dimmer so the hierarchy (Apps -> category) is visually obvious. */
.sidebar-btn-sub {
  font-size: 11px; font-weight: 600;
  padding: 6px 12px 6px 22px;
  color: #4c525a;
}
.sidebar-btn-sub:hover { color: #9298a0; }
.sidebar-btn-sub.sidebar-btn-active {
  border-left: 3px solid #e8a54b;
  padding-left: 19px;
}
/* keep tab-btn alias for compat */
.tab-row { background: #0b0d10; border-right: 1px solid #1d2126; }
.tab-btn { background: transparent; color: #5a6067; border-radius: 8px; border: none; font-size: 12px; font-weight: 600; padding: 8px 12px; }
.tab-btn:hover  { background: alpha(#5eb3c7, 0.08); color: #a8adb4; }
.tab-btn-active { background: alpha(#e8a54b, 0.13); color: #e8a54b; font-weight: 800; }

/* App cards */
.app-card {
  background: #15181c; border-radius: 14px;
  border: 1px solid #1f2328; padding: 4px;
  animation: slide-in-up 320ms ease both;
}
.app-card:hover { border-color: alpha(#e8a54b, 0.42); }
.app-icon-label { font-size: 24px; min-width: 42px; min-height: 42px; }
.app-name       { font-size: 13px; font-weight: 700; color: #e2e4e5; }
.app-pkg        { font-size: 10px; color: #3a3f46; font-family: monospace; }

/* Install buttons */
.btn-install     { background: #e8a54b; color: #14161a; border-radius: 9px; font-weight: 800; font-size: 11px; letter-spacing: 1px; padding: 6px 14px; min-width: 78px; }
.btn-install:hover    { background: #f0b566; }
.btn-install:disabled { background: #1f2328; color: #40454c; }
.btn-installing  { background: #22262c; color: #5a6067; border-radius: 9px; font-weight: 700; font-size: 11px; padding: 6px 14px; min-width: 78px; }
.btn-done        { background: #10241a; color: #7fb069; border-radius: 9px; font-weight: 800; font-size: 11px; padding: 6px 14px; border: 1px solid #274a34; min-width: 78px; }
.btn-reinstall   { background: #1c2027; color: #5eb3c7; border-radius: 9px; font-weight: 800; font-size: 13px; padding: 6px 10px; min-width: 30px; border: 1px solid #2a3f4a; }
.btn-reinstall:hover    { background: #232a33; color: #8ecbd8; }
.btn-reinstall:disabled { background: #16191d; color: #3a3f46; }
.btn-uninstall   { background: #1c1214; color: #c65d5d; border-radius: 9px; font-weight: 800; font-size: 13px; padding: 6px 10px; min-width: 30px; border: 1px solid #4a2626; }
.btn-uninstall:hover    { background: #331a1a; color: #e07a7a; }
.btn-uninstall:disabled { background: #16191d; color: #3a3f46; }
.btn-error       { background: #271414; color: #c65d5d; border-radius: 9px; font-weight: 800; font-size: 11px; padding: 6px 14px; border: 1px solid #4a2626; min-width: 78px; }

/* Fix cards */
.fix-card       { background: #15181c; border-radius: 14px; border: 1px solid #1f2328; padding: 6px; animation: slide-in-up 320ms ease both; }
.fix-card:hover { border-color: alpha(#5a6067, 0.5); }
.fix-icon       { font-size: 22px; }
.fix-name       { font-size: 13px; font-weight: 700; color: #e2e4e5; }
.fix-desc       { font-size: 10px; color: #3a3f46; }
.btn-fix         { background: #171b28; color: #5eb3c7; border-radius: 9px; font-weight: 700; font-size: 11px; padding: 6px 14px; border: 1px solid #26384a; letter-spacing: 1px; min-width: 70px; }
.btn-fix:hover   { background: #1c2436; }
.btn-fix:disabled { background: #14161a; color: #3a3f46; border-color: #1f2328; }
.btn-fix-running { background: #14201a; color: #7fb069; border-radius: 9px; font-weight: 700; font-size: 11px; padding: 6px 14px; min-width: 70px; }

/* Advanced fix buttons */
.btn-advanced { background: #1c1626; color: #b98fd1; border-radius: 9px; font-weight: 700; font-size: 11px; padding: 6px 14px; border: 1px solid #382a4a; letter-spacing: 1px; min-width: 100px; }
.btn-advanced:hover { background: #241d30; }
.btn-advanced:disabled { background: #14111c; color: #382a4a; border-color: #1c1826; }

/* Progress bar */
.install-progress { min-height: 4px; border-radius: 2px; }
.install-progress progress { background: #e8a54b; border-radius: 2px; }
.install-progress trough { background: #1f2328; border-radius: 2px; }

/* Terminal */
.terminal-panel     { background: #08090b; border-radius: 0 0 12px 12px; border: 1px solid #1f2328; border-top: none; }
.terminal-titlebar  { background: #111418; border-radius: 12px 12px 0 0; border: 1px solid #1f2328; padding: 6px 12px; }
.terminal-fab { min-width: 44px; min-height: 44px; padding: 0; border-radius: 50%; background: #171a1e; color: #e8a54b; border: 1px solid #30353c; font-size: 18px; font-weight: 800; box-shadow: 0 4px 16px alpha(#000000, 0.45); }
.terminal-fab:hover { background: #22262c; }
.terminal-title     { font-size: 10px; font-weight: 700; color: #3a3f46; letter-spacing: 2px; }
.terminal-dot-red    { background: #c65d5d; border-radius: 50%; min-width: 10px; min-height: 10px; }
.terminal-dot-yellow { background: #e8a54b; border-radius: 50%; min-width: 10px; min-height: 10px; }
.terminal-dot-green  { background: #7fb069; border-radius: 50%; min-width: 10px; min-height: 10px; }
.terminal-view {
  background: transparent; color: #b0b5bc;
  font-family: "JetBrains Mono","Fira Code","Hack","Monospace",monospace;
  font-size: 11px; padding: 4px;
}
.terminal-input {
  background: transparent; color: #7fb069;
  font-family: "JetBrains Mono","Fira Code","Hack","Monospace",monospace;
  font-size: 11px; border: none; box-shadow: none; caret-color: #e8a54b;
}
.terminal-prompt-label { color: #e8a54b; font-family: "JetBrains Mono","Fira Code","Hack","Monospace",monospace; font-size: 11px; font-weight: 700; padding: 0 4px; }
.terminal-input-row    { background: #0e1013; border-top: 1px solid #1f2328; padding: 4px 8px; border-radius: 0 0 12px 12px; }
.term-clear-btn { background: alpha(#3a3f46, 0.3); color: #5a6067; border-radius: 6px; font-size: 10px; padding: 2px 8px; border: 1px solid #1f2328; }
.term-clear-btn:hover { background: alpha(#3a3f46, 0.6); color: #a8adb4; }

/* ── About button ── */
.about-btn {
  background: alpha(#5a6067, 0.15); color: #5a6067;
  border-radius: 50%; border: 1px solid alpha(#5a6067, 0.3);
  font-size: 13px; font-weight: 700;
  min-width: 28px; min-height: 28px;
  padding: 0;
  transition: background 150ms, color 150ms;
}
.about-btn:hover { background: alpha(#e8a54b, 0.2); color: #e8a54b; border-color: alpha(#e8a54b,0.45); }
.nexis-header .about-btn {
  box-shadow: 0 0 8px alpha(#5eb3c7, 0.32), 0 0 16px alpha(#b98fd1, 0.12);
  transition: box-shadow 180ms ease, background 180ms ease, color 180ms ease;
}
.nexis-header .about-btn:hover {
  box-shadow: 0 0 12px alpha(#5eb3c7, 0.58), 0 0 23px alpha(#b98fd1, 0.30);
}

/* ── Uninstall dialog button ── */
.uninstall-red-btn {
  background: #331a1a; color: #c65d5d;
  border-radius: 10px; font-weight: 800; font-size: 12px;
  padding: 8px 22px; border: 1px solid #4a2626;
  letter-spacing: 1px;
  transition: background 150ms;
}
.uninstall-red-btn:hover { background: #4a2222; }

/* Misc */
.dim-sep { background: #1f2328; min-height: 1px; }

/* ── Undo bar ── */
.undo-bar {
  background: #101a12; border-bottom: 1px solid #223a24;
  padding: 6px 22px;
}
.undo-label { font-size: 11px; font-weight: 700; color: #9ecb9e; letter-spacing: 1px; }
.undo-btn {
  background: #1c3320; color: #7fb069;
  border-radius: 8px; font-weight: 800; font-size: 11px;
  padding: 5px 14px; border: 1px solid #2e4c32;
  transition: background 150ms;
}
.undo-btn:hover { background: #223e28; }

/* ── Task manager bar ── */
.task-bar {
  background: #111418; border-top: 1px solid #1f2328;
  padding: 5px 22px;
}
.task-label { font-size: 11px; font-weight: 700; color: #5eb3c7; letter-spacing: 1px; }
.task-cancel-btn {
  background: #271414; color: #c65d5d;
  border-radius: 8px; font-weight: 700; font-size: 11px;
  padding: 4px 12px; border: 1px solid #4a2626;
}
.task-cancel-btn:hover { background: #331a1a; }

/* ── History page ── */
.history-card {
  background: #15181c; border-radius: 12px;
  border: 1px solid #1f2328; padding: 4px;
  animation: slide-in-up 280ms ease both;
}
.history-action-install  { color: #7fb069; font-size: 11px; font-weight: 700; }
.history-action-remove   { color: #c65d5d; font-size: 11px; font-weight: 700; }
.history-action-fix      { color: #5eb3c7; font-size: 11px; font-weight: 700; }
.history-action-system   { color: #e8a54b; font-size: 11px; font-weight: 700; }
.history-status-success  { color: #7fb069; font-size: 10px; font-weight: 800; }
.history-status-failed   { color: #c65d5d; font-size: 10px; font-weight: 800; }
.history-pkg  { font-size: 12px; font-weight: 700; color: #e2e4e5; }
.history-time { font-size: 10px; color: #3a3f46; font-family: monospace; }
.history-detail { font-size: 11px; color: #8a8f96; }
.history-clear-btn {
  background: alpha(#c65d5d, 0.10); color: #c65d5d;
  border-radius: 8px; font-weight: 700; font-size: 11px;
  padding: 5px 12px; border: 1px solid alpha(#c65d5d, 0.3);
}
.history-clear-btn:hover { background: alpha(#c65d5d, 0.22); }

/* ── Diagnostics page ── */
.diag-card {
  background: #15181c; border-radius: 12px;
  border: 1px solid #1f2328; padding: 10px 16px;
  animation: slide-in-up 280ms ease both;
}
.diag-section-title { font-size: 13px; font-weight: 700; color: #5eb3c7; }
.diag-key   { font-size: 11px; color: #5a6067; font-family: monospace; }
.diag-value { font-size: 11px; color: #e2e4e5; font-family: monospace; font-weight: 600; }
.diag-export-btn {
  background: #171b28; color: #5eb3c7;
  border-radius: 9px; font-weight: 800; font-size: 12px;
  padding: 7px 18px; border: 1px solid #263854; letter-spacing: 1px;
}
.diag-export-btn:hover { background: #1c2436; }
.diag-run-btn {
  background: #e8a54b; color: #14161a;
  border-radius: 9px; font-weight: 800; font-size: 12px;
  padding: 7px 18px; letter-spacing: 1px; transition: background 150ms;
}
.diag-run-btn:hover { background: #f0b566; }

/* ── System File Check (scan for missing/modified package files) ── */
.sfc-backdrop {
  background: rgba(0, 0, 0, 0.82);
  padding: 30px;
}
.sfc-card {
  background: #15181c;
  border-radius: 18px;
  border: 1px solid #2a2f36;
}
.sfc-title-row {
  padding: 18px 22px 12px 22px;
  border-bottom: 1px solid #1f2328;
}
.sfc-icon  { font-size: 20px; }
.sfc-title { font-size: 15px; font-weight: 800; color: #e2e4e5; letter-spacing: 0.5px; }
.sfc-subtitle { font-size: 11px; color: #5a6067; margin-top: 2px; }
.sfc-close-btn {
  background: alpha(#5a6067, 0.15); color: #80858c;
  border-radius: 50%; min-width: 26px; min-height: 26px; padding: 0;
  border: 1px solid alpha(#5a6067, 0.3);
}
.sfc-close-btn:hover { background: alpha(#c65d5d, 0.2); color: #c65d5d; }
.sfc-scroll { min-height: 320px; }
.sfc-group-label {
  font-size: 10px; font-weight: 800; letter-spacing: 2px;
  padding: 12px 4px 6px 4px;
}
.sfc-group-label-missing  { color: #7fb069; }
.sfc-group-label-modified { color: #c65d5d; }
.sfc-empty-label { font-size: 12px; color: #40454c; font-style: italic; padding: 8px 4px; }
.sfc-file-row {
  border-radius: 8px; padding: 6px 10px;
  transition: background 120ms ease;
}
.sfc-file-row:hover { background: alpha(#5a6067, 0.08); }
.sfc-file-path { font-size: 11px; font-family: monospace; color: #c4c8ce; }
.sfc-file-path-modified { font-size: 11px; font-family: monospace; color: #d47575; font-weight: 600; }
.sfc-file-pkg  { font-size: 10px; color: #4c525a; }
.sfc-btn-row {
  padding: 12px 22px 18px 22px;
  border-top: 1px solid #1f2328;
}
.sfc-select-all-btn {
  background: #171b28; color: #5eb3c7;
  border-radius: 9px; font-weight: 700; font-size: 11px;
  padding: 8px 16px; border: 1px solid #263854;
}
.sfc-select-all-btn:hover { background: #1c2436; }
.sfc-fix-btn {
  background: #e8a54b; color: #14161a;
  border-radius: 9px; font-weight: 800; font-size: 12px;
  padding: 8px 20px; letter-spacing: 0.5px; border: none;
}
.sfc-fix-btn:hover { background: #f0b566; }
.sfc-fix-btn:disabled { background: #1f2328; color: #40454c; }
.sfc-scan-status { font-size: 11px; color: #5a6067; }
.sfc-selected-count { font-size: 11px; font-weight: 700; color: #e8a54b; }

/* ── Backup badge ── */
.backup-badge {
  background: #1a140a; color: #e8a54b;
  border-radius: 20px; padding: 4px 14px;
  font-size: 10px; font-weight: 700;
  border: 1px solid #3a2c10;
}
.svc-status-active   { background: #10241a; color: #7fb069; border-radius: 20px; padding: 4px 12px; font-size: 10px; font-weight: 700; border: 1px solid #274a34; }
.svc-status-inactive { background: #1a1e23; color: #5a6067; border-radius: 20px; padding: 4px 12px; font-size: 10px; font-weight: 700; border: 1px solid #2a2f36; }
.svc-status-unknown  { background: #271414; color: #c65d5d; border-radius: 20px; padding: 4px 12px; font-size: 10px; font-weight: 700; border: 1px solid #4a2626; }
.btn-svc-start { background: #10241a; color: #7fb069; border-radius: 9px; font-weight: 700; font-size: 11px; padding: 6px 12px; border: 1px solid #274a34; min-width: 56px; }
.btn-svc-start:hover { background: #163325; }
.btn-svc-stop  { background: #271414; color: #c65d5d; border-radius: 9px; font-weight: 700; font-size: 11px; padding: 6px 12px; border: 1px solid #4a2626; min-width: 56px; }
.btn-svc-stop:hover { background: #331a1a; }
.btn-svc:disabled { background: #14161a; color: #3a3f46; border-color: #1f2328; }

/* ── Update page ── */
.update-card {
  background: #15181c; border-radius: 14px;
  border: 1px solid #1f2328; padding: 4px;
  animation: slide-in-up 320ms ease both;
}
.update-card:hover { border-color: alpha(#7fb069, 0.4); }
.update-version    { font-size: 10px; color: #7fb069; font-family: monospace; }
.update-version-na { font-size: 10px; color: #40454c; font-family: monospace; font-style: italic; }
.btn-update {
  background: #10241a; color: #7fb069;
  border-radius: 9px; font-weight: 800; font-size: 11px;
  padding: 6px 14px; border: 1px solid #274a34;
  letter-spacing: 1px; min-width: 78px;
}
.btn-update:hover    { background: #163325; }
.btn-update:disabled { background: #0e1611; color: #24322a; border-color: #14201a; }
.btn-update-all {
  background: #7fb069; color: #0d0f12;
  border-radius: 10px; font-weight: 900; font-size: 12px;
  padding: 8px 20px; letter-spacing: 1px; border: none;
}
.btn-update-all:hover    { background: #93c07e; }
.btn-update-all:disabled { background: #10241a; color: #24382c; }
.update-status-bar {
  background: #111418; border-radius: 10px;
  border: 1px solid #1f2328; padding: 10px 16px;
}
.update-status-ok  { font-size: 12px; font-weight: 700; color: #7fb069; }
.update-status-lbl { font-size: 12px; font-weight: 700; color: #5a6067; }

/* ── Windows apps / gaming section ── */
.win-app-card { background: #15181c; border-radius: 14px; border: 1px solid #241c2e; padding: 4px; animation: slide-in-up 320ms ease both; }
.win-app-card:hover { border-color: alpha(#b98fd1, 0.42); }
.btn-win     { background: #1c1626; color: #b98fd1; border-radius: 9px; font-weight: 800; font-size: 11px; letter-spacing: 1px; padding: 6px 14px; min-width: 78px; border: 1px solid #382a4a; }
.btn-win:hover    { background: #241d30; }
.btn-win:disabled { background: #1f2328; color: #40454c; border-color: #1f2328; }
.screen-fix-card { background: #15181c; border-radius: 14px; border: 1px solid #1a232e; padding: 6px; animation: slide-in-up 320ms ease both; }
.screen-fix-card:hover { border-color: alpha(#5eb3c7, 0.42); }
.btn-screen  { background: #0f1c24; color: #5eb3c7; border-radius: 9px; font-weight: 700; font-size: 11px; padding: 6px 14px; border: 1px solid #234050; letter-spacing: 1px; min-width: 70px; }
.btn-screen:hover   { background: #142735; }
.btn-screen:disabled { background: #14161a; color: #3a3f46; border-color: #1f2328; }
.pkg-backup-card { background: #15181c; border-radius: 14px; border: 1px solid #1a2418; padding: 12px 16px; }
.notify-bar { background: #0f1c12; border-bottom: 1px solid #223a26; padding: 7px 22px; }
.notify-label { font-size: 11px; font-weight: 700; color: #7fc292; letter-spacing: 1px; }

/* ── spinners ── */
.sudo-spinner  { margin-left: 4px; }
.yay-spinner   { margin-left: 6px; }
.app-spinner   { margin-right: 4px; }

/* ── search bar ── */
.search-entry {
  background: linear-gradient(160deg, #181c21 0%, #131619 100%);
  color: #eceae4;
  border-radius: 10px; border: 1px solid #2a2f36;
  font-size: 12px; min-width: 240px;
  transition: border-color 150ms ease;
}
.search-entry:focus {
  border-color: #e8a54b;
  box-shadow: 0 0 0 3px alpha(#e8a54b, 0.14), 0 0 16px alpha(#e8a54b, 0.16);
}
.search-clear-btn {
  background: alpha(#3a3f46, 0.3); color: #5a6067;
  border-radius: 8px; font-size: 11px; padding: 4px 10px;
  border: 1px solid #1f2328;
}
.search-clear-btn:hover { background: alpha(#3a3f46, 0.6); color: #a8adb4; }
.search-empty-label { font-size: 13px; color: #40454c; font-style: italic; }

/* ── app desc ── */
.app-desc { font-size: 10px; color: #565c64; font-style: italic; }

/* ── sudo warning bar ── */
.sudo-warning-bar {
  background: #1c1626;
  border-bottom: 1px solid alpha(#b98fd1, 0.3);
  padding: 3px 22px;
}
.sudo-warning-label { font-size: 11px; font-weight: 700; color: #b98fd1; letter-spacing: 0.5px; }

/* ── uninstall sudo overlay ── */
.uninstall-sudo-overlay { background: alpha(#0d0f12, 0.96); }
.uninstall-sudo-box {
  background: #1c1214;
  border-radius: 20px;
  border: 2px solid alpha(#c65d5d, 0.5);
  padding: 36px 48px;
  min-width: 420px;
}
.uninstall-sudo-icon  { font-size: 52px; }
.uninstall-sudo-title { font-size: 20px; font-weight: 900; color: #c65d5d; letter-spacing: 2px; margin-top: 10px; }
.uninstall-sudo-body  { font-size: 13px; color: #8a8f96; margin-top: 8px; }
.uninstall-sudo-entry {
  background: #181215; color: #e2e4e5;
  border-radius: 10px; border: 2px solid #3a2222;
  font-family: monospace; font-size: 13px;
  min-width: 280px; margin-top: 14px;
}
.uninstall-sudo-entry:focus { border-color: #c65d5d; }
.uninstall-sudo-err  { font-size: 12px; font-weight: 700; color: #c65d5d; margin-top: 6px; }
.uninstall-confirm-btn {
  background: #c65d5d; color: #14161a;
  border-radius: 10px; font-weight: 900; font-size: 13px;
  padding: 10px 24px; border: none; margin-top: 16px;
}
.uninstall-confirm-btn:hover    { background: #d47575; }
.uninstall-confirm-btn:disabled { background: #3a2222; color: #5c4444; }
.uninstall-cancel-btn {
  background: #1f2328; color: #80858c;
  border-radius: 10px; font-weight: 700; font-size: 13px;
  padding: 10px 24px; border: 1px solid #2a2f36; margin-top: 16px;
}
.uninstall-cancel-btn:hover { background: #262b31; color: #aeb3ba; }

/* ── sudo-required overlay ── */
.sudo-required-overlay {
  background: alpha(#0d0f12, 0.94);
}
.sudo-required-box {
  background: #15181c;
  border-radius: 20px;
  border: 2px solid alpha(#e8a54b, 0.45);
  padding: 36px 48px;
}
.sudo-required-icon  { font-size: 56px; }
.sudo-required-title {
  font-size: 20px; font-weight: 900; color: #e8a54b;
  letter-spacing: 2px; margin-top: 10px;
}
.sudo-required-body  { font-size: 13px; color: #80858c; margin-top: 8px; }
.sudo-required-arrow { font-size: 12px; font-weight: 700; color: #5eb3c7; margin-top: 14px; letter-spacing: 1px; }
.sudo-required-btn {
  background: #e8a54b; color: #14161a;
  border-radius: 12px; font-weight: 900; font-size: 13px;
  padding: 10px 28px; letter-spacing: 1px; margin-top: 18px;
  border: none;
}
.sudo-required-btn:hover { background: #f0b566; }

/* ── yay-required overlay ── */
.yay-overlay {
  background: alpha(#0d0f12, 0.96);
}
.yay-overlay-box {
  background: #15181c;
  border-radius: 20px;
  border: 2px solid alpha(#e8a54b, 0.45);
  padding: 40px 48px;
}
.yay-overlay-icon  { font-size: 64px; }
.yay-overlay-title {
  font-size: 22px; font-weight: 900; color: #e8a54b;
  letter-spacing: 2px; margin-top: 12px;
}
.yay-overlay-body  { font-size: 13px; color: #80858c; margin-top: 8px; }
.yay-overlay-arrow { font-size: 13px; font-weight: 700; color: #5eb3c7; margin-top: 16px; letter-spacing: 1px; }
.yay-overlay-btn {
  background: #e8a54b; color: #14161a;
  border-radius: 12px; font-weight: 900; font-size: 13px;
  padding: 10px 28px; letter-spacing: 1px; margin-top: 20px;
  border: none;
}
.yay-overlay-btn:hover { background: #f0b566; }
.yay-overlay-skip {
  background: transparent; color: #9aa1a8; border: 1px solid #343b43;
  border-radius: 12px; font-weight: 700; font-size: 12px; padding: 9px 24px; margin-top: 12px;
}
.yay-overlay-skip:hover { color: #e2e4e5; border-color: #5a636d; }

/* ── Driver warning overlay ── */
.driver-warn-backdrop {
  background: rgba(0, 0, 0, 0.80);
  padding: 40px;
}
.driver-warn-card {
  background: #15181c;
  border-radius: 18px;
  border: 1px solid #2a2f36;
}
.driver-warn-title-row {
  padding: 20px 24px 14px 24px;
  border-bottom: 1px solid #1f2328;
}
.driver-warn-icon { font-size: 24px; }
.driver-warn-title {
  font-size: 16px; font-weight: 800;
  color: #e8a54b; letter-spacing: 1px;
}
.driver-warn-body {
  padding: 18px 24px;
}
.driver-warn-line {
  font-size: 12px; color: #c4c8ce;
  line-height: 1.5;
}
.driver-warn-line-red {
  font-size: 12px; color: #d47575;
  font-weight: 700; line-height: 1.5;
}
.driver-warn-sep { background: #1f2328; min-height: 1px; }
.driver-warn-btn-row {
  padding: 14px 24px 20px 24px;
}
.driver-warn-cancel-btn {
  background: #171b28; color: #5eb3c7;
  border-radius: 10px; font-weight: 700; font-size: 12px;
  padding: 10px 18px; border: 1px solid #263854;
  transition: background 150ms;
}
.driver-warn-cancel-btn:hover { background: #1c2436; }
.driver-warn-proceed-btn {
  background: #4a2222; color: #e8a3a3;
  border-radius: 10px; font-weight: 800; font-size: 12px;
  padding: 10px 18px; border: 1px solid #5c2a2a;
  transition: background 150ms;
}
.driver-warn-proceed-btn:hover { background: #5c2a2a; }

/* ── System File Integrity scan overlay ── */
.sfi-backdrop { background: rgba(0, 0, 0, 0.82); padding: 30px; }
.sfi-card {
  background: #15181c;
  border-radius: 18px;
  border: 1px solid #2a2f36;
}
.sfi-title-row {
  padding: 18px 24px 14px 24px;
  border-bottom: 1px solid #1f2328;
}
.sfi-title-icon { font-size: 20px; }
.sfi-title { font-size: 15px; font-weight: 800; color: #e2e4e5; letter-spacing: 0.5px; }
.sfi-scroll-body { padding: 4px 24px; }
.sfi-section-label-missing {
  font-size: 12px; font-weight: 800; color: #7fb069; letter-spacing: 1px;
  margin-top: 14px; margin-bottom: 6px;
}
.sfi-section-label-modified {
  font-size: 12px; font-weight: 800; color: #c65d5d; letter-spacing: 1px;
  margin-top: 14px; margin-bottom: 6px;
}
.sfi-modified-warning {
  font-size: 11px; color: #d47575; line-height: 1.5;
  background: alpha(#c65d5d, 0.08); border: 1px solid alpha(#c65d5d, 0.25);
  border-radius: 8px; padding: 8px 10px; margin-bottom: 8px;
}
.sfi-row {
  background: #1a1e23; border-radius: 10px;
  border: 1px solid #23272d;
  padding: 8px 12px; margin-bottom: 6px;
}
.sfi-row-modified {
  background: #1c1416; border-radius: 10px;
  border: 1px solid #3a2626;
  padding: 8px 12px; margin-bottom: 6px;
}
.sfi-pkg-name { font-size: 12px; font-weight: 700; color: #e2e4e5; }
.sfi-pkg-name-modified { font-size: 12px; font-weight: 700; color: #d47575; }
.sfi-file-path { font-size: 10px; color: #6b7178; font-family: monospace; }
.sfi-file-path-modified { font-size: 10px; color: #8a5c5c; font-family: monospace; }
.sfi-lock-icon { font-size: 12px; color: #6b7178; }
.sfi-empty-label { font-size: 12px; color: #40454c; font-style: italic; padding: 8px 0; }
.sfi-scanning-label { font-size: 13px; color: #8a8f96; padding: 20px; }
.sfi-btn-row {
  padding: 14px 24px 20px 24px;
  border-top: 1px solid #1f2328;
}
.sfi-select-all-btn {
  background: #171b28; color: #5eb3c7;
  border-radius: 10px; font-weight: 700; font-size: 12px;
  padding: 9px 16px; border: 1px solid #263854;
}
.sfi-select-all-btn:hover { background: #1c2436; }
.sfi-repair-btn {
  background: #e8a54b; color: #14161a;
  border-radius: 10px; font-weight: 800; font-size: 12px;
  padding: 9px 18px; border: none;
}
.sfi-repair-btn:hover    { background: #f0b566; }
.sfi-repair-btn:disabled { background: #1f2328; color: #40454c; }
.sfi-close-btn {
  background: #1f2328; color: #80858c;
  border-radius: 10px; font-weight: 700; font-size: 12px;
  padding: 9px 16px; border: 1px solid #2a2f36;
}
.sfi-close-btn:hover { background: #262b31; color: #aeb3ba; }
.sfi-scan-btn {
  background: #171b28; color: #5eb3c7;
  border-radius: 9px; font-weight: 700; font-size: 11px;
  padding: 6px 14px; border: 1px solid #26384a; letter-spacing: 1px; min-width: 100px;
}
.sfi-scan-btn:hover { background: #1c2436; }
.sfi-scan-btn:disabled { background: #14161a; color: #3a3f46; border-color: #1f2328; }

/* ── Recovery tab ── */
.recovery-status-card {
  background: #0d1117; border-radius: 14px;
  border: 1px solid #1e2a3a; padding: 18px 22px;
}
.recovery-status-installed {
  background: #061a0e; border-radius: 14px;
  border: 1px solid #0d4a1e; padding: 18px 22px;
}
.recovery-title { font-size: 15px; font-weight: 800; color: #c8d0e8; letter-spacing: 1px; }
.recovery-sub   { font-size: 13px; color: #cbd5e1; }
.recovery-ok    { font-size: 12px; font-weight: 700; color: #4ade80; }
.recovery-warn  { font-size: 13px; font-weight: 800; color: #fb7185; }
.recovery-err   { font-size: 12px; font-weight: 700; color: #f87171; }
.btn-recovery-install {
  background: #e94560; color: white; border-radius: 10px;
  font-weight: 800; font-size: 12px; padding: 10px 22px;
  letter-spacing: 1px; border: none; transition: background 150ms;
}
.btn-recovery-install:hover    { background: #c8304a; }
.btn-recovery-install:disabled { background: #343247; color: #d1d5e5; border: 1px solid #77758d; }
.btn-recovery-action {
  background: #1a1a3e; color: #818cf8; border-radius: 10px;
  font-weight: 700; font-size: 11px; padding: 8px 18px;
  border: 1px solid #2a2a60; transition: background 150ms;
}
.btn-recovery-action:hover    { background: #22224a; }
.btn-recovery-action:disabled { background: #29293a; color: #c3c7d8; border: 1px solid #55566a; }
.recovery-step-done { font-size: 11px; color: #34d399; font-weight: 700; }
.recovery-step-run  { font-size: 11px; color: #fbbf24; font-weight: 700; }
.recovery-step-wait { font-size: 11px; color: #3a4060; }
.recovery-step-err  { font-size: 11px; color: #f87171; font-weight: 700; }
.recovery-progress {
  min-height: 10px; border-radius: 6px;
}
.recovery-progress trough { background: #171a2d; border-radius: 6px; }
.recovery-progress progress {
  background: linear-gradient(90deg, #818cf8, #34d399);
  border-radius: 6px;
}
/* Shared recovery/sound modal surface. */
.sound-wizard-card {
  background: #15181c; border-radius: 18px;
  border: 1px solid #2b3340; padding: 0;
  box-shadow: 0 12px 34px alpha(#000, 0.45);
}
.sound-wizard-title { font-size: 16px; font-weight: 800; color: #e2e8f0; }
/* Separate popup windows: the window itself is the dark card, so there is no
   second, larger black rectangle behind a smaller card. */
window.nexis-popup {
  background: #15181c; border: 1px solid #2b3340; border-radius: 18px;
}
/* While the user scrolls, pause the always-running animations so the window is not
   repainting them every frame on top of the scrolling itself. */
window.nexis-scrolling .nexis-header,
window.nexis-scrolling .nexis-header-accent,
window.nexis-scrolling .nexis-wordmark,
window.nexis-scrolling .nexis-cursor,
window.nexis-scrolling .download-banner-icon,
window.nexis-scrolling .download-progress progress { animation-play-state: paused; }
.nexis-popup-card { background: transparent; border: none; box-shadow: none; border-radius: 18px; }
.sound-wizard-body { padding: 18px 22px 22px; }
.recovery-disk-row  { background: #111128; border-radius: 10px; padding: 10px 14px; }
.recovery-disk-name { font-size: 12px; font-weight: 700; color: #c8d0e8; }
.recovery-disk-info { font-size: 10px; color: #4a5568; font-family: monospace; }
.welcome-recovery-box {
  background: #0a1a2a; border-radius: 12px;
  border: 1px solid #1e3a5a; padding: 14px 18px; margin-top: 8px;
}
.welcome-recovery-title { font-size: 12px; font-weight: 800; color: #60a5fa; }
.welcome-recovery-desc  { font-size: 11px; color: #6b7a99; }

/* ── Category chips above the app list ── */
.cat-chip-row { margin-bottom: 2px; }
.cat-chip-row flowboxchild { padding: 0; min-height: 0; }
.cat-chip {
  background: alpha(#ffffff, 0.04); color: #a3aab2; border: 1px solid #272d34;
  border-radius: 14px; padding: 3px 13px; min-height: 0; font-size: 11px; font-weight: 700;
}
.cat-chip:hover { color: #e2e4e5; border-color: #414a54; background: alpha(#ffffff, 0.07); }
.cat-chip-active, .cat-chip-active:hover {
  background: alpha(#e8a54b, 0.16); color: #e8a54b; border-color: alpha(#e8a54b, 0.55);
}

/* ── Sidebar density: all ten page links fit without scrolling ── */
.sidebar-btn { padding-top: 6px; padding-bottom: 6px; }
.sidebar-group-label { padding-top: 9px; }

/* ── Readability pass: text that was far too dim to read comfortably ── */
.app-pkg { color: #7d8085; }
.fix-desc { color: #7d8085; }
.history-time { color: #7d8085; }
.recovery-step-wait { color: #7b7f94; }
.gsearch-empty-label { color: #7b7f83; }
.search-empty-label { color: #7b7f83; }
.sfc-empty-label { color: #7b7f83; }
.sfi-empty-label { color: #7b7f83; }
.update-version-na { color: #7b7f83; }
.sfc-file-pkg { color: #7b7f85; }
.recovery-disk-info { color: #77808e; }
.app-desc { color: #7b8086; }
.badge-checking { color: #7b8085; }
.diag-key { color: #7b8085; }
.gsearch-result-meta { color: #7b8085; }
.sfc-scan-status { color: #7b8085; }
.sfc-subtitle { color: #7b8085; }
.sudo-label { color: #7b8085; }
.svc-status-inactive { color: #7b8085; }
.update-status-lbl { color: #7b8085; }
.sfi-file-path-modified { color: #9d7676; }
.sfi-file-path { color: #7a7f86; }
.sfi-lock-icon { color: #7a7f86; }
.welcome-recovery-desc { color: #717f9d; }
.sidebar-group-label { color: #707478; }
.nexis-version { color: #717578; }
.section-eyebrow { color: #71757a; }
.terminal-title { color: #71757a; }
.nexis-tagline { color: #6f747a; }
.sidebar-btn { color: #82868b; }
.sidebar-btn-sub { color: #7b7f85; }
/* Disabled buttons: still clearly inactive, but their label is readable */
.sudo-entry:disabled { color: #64686e; }
.sudo-btn:disabled { color: #6e7277; }
.yay-install-btn:disabled { color: #766a51; }
.batch-btn:disabled { color: #62686e; }
.btn-install:disabled { color: #6e7277; }
.btn-reinstall:disabled { color: #676b71; }
.btn-uninstall:disabled { color: #676b71; }
.btn-fix:disabled { color: #65696f; }
.btn-advanced:disabled { color: #6c6179; }
.sfc-fix-btn:disabled { color: #6e7277; }
.btn-svc:disabled { color: #65696f; }
.btn-update:disabled { color: #5f6964; }
.btn-update-all:disabled { color: #647269; }
.btn-win:disabled { color: #6e7277; }
.btn-screen:disabled { color: #65696f; }
.uninstall-confirm-btn:disabled { color: #857373; }
.sfi-repair-btn:disabled { color: #6e7277; }
.sfi-scan-btn:disabled { color: #65696f; }
"""
SPLASH_CSS = b"""
window.nexis-splash {
  background: #0c0f12; border: 1px solid #222a31; border-radius: 16px;
}
.nexis-splash-word {
  font-size: 46px; font-weight: 900; color: #eae7e1; letter-spacing: 7px;
  font-family: "JetBrains Mono","Fira Code","Hack","Monospace",monospace;
}
.nexis-splash-cursor { font-size: 40px; color: #e8a54b; margin-left: 3px; }
.nexis-splash-tag { font-size: 10px; font-weight: 700; color: #565c62; letter-spacing: 4px; }
.nexis-splash-status { font-size: 12px; color: #8a929a; }
.nexis-splash-version { font-size: 10px; color: #3a3f44; font-family: monospace; letter-spacing: 1px; }
progressbar.nexis-splash-bar trough { min-height: 4px; background: #161c22; border-radius: 4px; border: none; }
progressbar.nexis-splash-bar progress { min-height: 4px; background: #e8a54b; border-radius: 4px; border: none; }
"""


class NexisSplash(Gtk.Window):
    """Small loading screen shown while the main window is being built.

    The main window is large (every page is built up front), which used to
    leave the user staring at nothing. This stays on screen, with a progress
    bar, until the real window is ready and presented.
    """

    def __init__(self, app):
        super().__init__(application=app)
        self.set_title("NEXIS")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_default_size(440, 270)
        provider = Gtk.CssProvider()
        provider.load_from_data(SPLASH_CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.add_css_class("nexis-splash")

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.set_margin_top(34); box.set_margin_bottom(26)
        box.set_margin_start(40); box.set_margin_end(40)
        box.set_valign(Gtk.Align.CENTER)

        word_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        word_row.set_halign(Gtk.Align.CENTER)
        word = Gtk.Label(label="NEXIS"); word.add_css_class("nexis-splash-word")
        cursor = Gtk.Label(label="█"); cursor.add_css_class("nexis-splash-cursor")
        cursor.set_valign(Gtk.Align.END)
        word_row.append(word); word_row.append(cursor)
        box.append(word_row)

        tag = Gtk.Label(label="CACHY OS TOOLKIT"); tag.add_css_class("nexis-splash-tag")
        tag.set_margin_top(4)
        box.append(tag)

        self._bar = Gtk.ProgressBar()
        self._bar.add_css_class("nexis-splash-bar")
        self._bar.set_margin_top(34)
        box.append(self._bar)

        self._status = Gtk.Label(label="Starting…")
        self._status.add_css_class("nexis-splash-status")
        self._status.set_halign(Gtk.Align.START)
        self._status.set_margin_top(10)
        box.append(self._status)

        ver = Gtk.Label(label=f"v{NEXIS_APP_VERSION}")
        ver.add_css_class("nexis-splash-version")
        ver.set_halign(Gtk.Align.END)
        ver.set_margin_top(14)
        box.append(ver)
        self.set_child(box)

    @staticmethod
    def _pump(wait=0.018):
        """Let GTK paint and animate for about one frame, without blocking."""
        ctx = GLib.MainContext.default()
        end = time.monotonic() + wait
        while True:
            for _ in range(200):
                if not ctx.iteration(False):
                    break
            if time.monotonic() >= end:
                break
            time.sleep(0.002)

    def show_and_wait(self):
        """Show the splash and give the compositor time to actually map it."""
        self.present()
        deadline = time.monotonic() + 0.4
        while not self.get_mapped() and time.monotonic() < deadline:
            self._pump(0.01)
        self._pump()

    def step(self, text, fraction):
        self._status.set_label(text)
        self._bar.set_fraction(max(0.0, min(1.0, fraction)))
        self._pump()


class NEXISApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id="com.nexis.cachy")
        self.connect("activate", self._on_activate)
        self._starting = False

    def do_startup(self):
        Adw.Application.do_startup(self)
        # Force dark mode via AdwStyleManager — the only supported way with libadwaita.
        # Never touch GtkSettings:gtk-application-prefer-dark-theme; libadwaita
        # explicitly warns against it and KDE may set it to 1, causing the warning.
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)

    def _on_activate(self, app):
        # Launching NEXIS again while it is open used to build a second full
        # window (and orphan the first). Bring the existing one forward instead.
        existing = getattr(self, "win", None)
        if existing is not None:
            existing.present()
            return
        if self._starting:
            return
        self._starting = True
        splash = NexisSplash(app)
        splash.show_and_wait()
        try:
            self.win = NEXISWindow(application=app, splash=splash)
        except Exception:
            splash.destroy()
            self._starting = False
            raise
        self.win.present()
        GLib.timeout_add(150, self._close_splash, splash)
        GLib.timeout_add(200, self.win._maybe_show_welcome)
        self._starting = False

    @staticmethod
    def _close_splash(splash):
        splash.destroy()
        return False

    def do_shutdown(self):
        if hasattr(self, "win"):
            self.win._cleanup_sudo_session()
        Adw.Application.do_shutdown(self)


# =============================================================================
class OperationManager:
    """Coordinate conflicting foreground operations and retain their state."""

    def __init__(self):
        self._lock = threading.RLock()
        self._operations = {}
        self._completed = []
        self._next_id = 1

    def start(self, operation_type, *, read_only=False):
        if not isinstance(operation_type, str) or not operation_type:
            raise ValueError("operation type must be a non-empty string")
        with self._lock:
            # Read-only checks may overlap each other and may coexist with
            # the start of an independent mutation. Once a mutating operation
            # is active, new work waits so queries do not race transactions.
            if any(not op["read_only"] for op in self._operations.values()):
                return None
            operation_id = f"nexis-op-{self._next_id:08x}"
            self._next_id += 1
            self._operations[operation_id] = {
                "operation_id": operation_id,
                "operation_type": operation_type,
                "start_time": time.time(),
                "state": "RUNNING",
                "cancellation_requested": False,
                "active_process": None,
                "lock_owner": threading.get_ident(),
                "result": None,
                "read_only": bool(read_only),
            }
            return operation_id

    def attach_process(self, operation_id, process):
        with self._lock:
            operation = self._operations.get(operation_id)
            if operation is None:
                return False
            operation["active_process"] = process
            return True

    def request_cancellation(self, operation_id):
        with self._lock:
            operation = self._operations.get(operation_id)
            if operation is None:
                return False
            operation["cancellation_requested"] = True
            operation["state"] = "CANCEL_REQUESTED"
            return True

    def finish(self, operation_id, result):
        with self._lock:
            operation = self._operations.get(operation_id)
            if operation is None:
                return False
            operation["state"] = "SUCCESS" if result else "FAILED"
            operation["result"] = bool(result)
            operation["active_process"] = None
            operation["finish_time"] = time.time()
            self._completed.append(dict(operation))
            del self._completed[:-100]
            del self._operations[operation_id]
            return True

    def active_operations(self):
        with self._lock:
            return tuple(dict(operation) for operation in self._operations.values())

    def completed_operations(self):
        with self._lock:
            return tuple(dict(operation) for operation in self._completed)


class CommandResult:
    """Structured result from one non-interactive diagnostic subprocess."""

    __slots__ = ("success", "stdout", "stderr", "returncode", "timed_out", "error_category")

    def __init__(self, success, stdout="", stderr="", returncode=None,
                 timed_out=False, error_category=None):
        self.success = bool(success)
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode
        self.timed_out = bool(timed_out)
        self.error_category = error_category

    def as_dict(self):
        return {name: getattr(self, name) for name in self.__slots__}


class NEXISWindow(Adw.ApplicationWindow):
    # Nexis-owned destructive actions pass through a named confirmation path.
    # The registry describes the action class; each prompt supplies the exact
    # package names, devices, or paths discovered for that operation.
    MANAGED_DESTRUCTIVE_ACTIONS = {
        "advanced_cleanup": (
            "Run Advanced Cleanup changes?",
            "Review the exact package and cache targets Nexis will remove.",
            "Continue cleanup"),
        "cache_cleanup": (
            "Clean package cache?",
            "Yay will inspect these cache locations and ask before deleting selected cached packages.",
            "Continue cache cleanup"),
        "recovery_uninstall": (
            "Uninstall Nexis Recovery?",
            "This removes the Recovery boot entry and the listed Nexis Recovery files.",
            "Uninstall Recovery"),
        "grub_modeset": (
            "Update GRUB for NVIDIA DRM?",
            "NEXIS will back up /etc/default/grub, add nvidia_drm.modeset=1, and regenerate the GRUB configuration.",
            "Update GRUB"),
    }

    def __init__(self, **kw):
        splash = kw.pop("splash", None)
        super().__init__(**kw)
        self._boot_splash = splash
        self._booting = True
        self._boot_deferred = []
        self.set_title("NEXIS")
        self.set_default_size(1280, 850)
        self._boot_step("Starting up…", 0.05)

        self.yay_ok       = False
        self.sudo_ok      = False
        # pacman = Arch-family package manager. Without it (e.g. Ubuntu, Fedora) the
        # package features cannot work, but the rest of the toolkit still can.
        self._pacman_available = shutil.which("pacman") is not None
        self._limited_mode = False
        self._running     = False
        self._operation_manager = OperationManager()
        self._active_operation_id = None
        self._active_pty_fds = set()
        self._pty_lock = threading.RLock()
        self._worker_threads = set()
        self._worker_lock = threading.RLock()
        self._shutting_down = False
        self._askpass_path = os.path.expanduser("~/.cache/nexis-askpass.sh")
        self._app_btns: dict[str, Gtk.Button] = {}
        self._app_reinstall_btns: dict[str, Gtk.Button] = {}
        self._app_uninstall_btns: dict[str, Gtk.Button] = {}
        self._driver_status_lbls: dict[str, Gtk.Label] = {}
        self._gpu_detected_devices: list[tuple[str, str, str, str]] = []
        self._gpu_detected_models: list[str] = []
        self._sudo_gated_buttons: list[tuple[Gtk.Button, object]] = []
        self._win_btns: dict[str, Gtk.Button] = {}
        self._search_query = ""
        # These maps are mutated while cards are rebuilt and while background
        # work schedules UI callbacks.  Keep map access serialized; actual GTK
        # changes still happen only in the main loop.
        self._service_widgets: dict[str, dict] = {}
        self._service_widgets_lock = threading.RLock()
        self._icon_placeholders: dict[str, tuple] = {}
        self._icon_placeholders_lock = threading.RLock()
        self._app_card_widgets: list[tuple] = []   # (outer_widget, app_dict)
        self._sudo_askpass_path = os.path.expanduser("~/.cache/nexis-sudo-askpass.py")
        self._sudo_askpass_socket = f"/tmp/nexis-sudo-askpass-{os.getuid()}-{os.getpid()}.sock"
        self._sudo_askpass_listener = None
        self._sudo_askpass_dialog = None
        self._sudo_askpass_active_request_id = None
        self._sudo_askpass_stopped = threading.Event()
        # Password from the top bar, kept in memory for this session only so sudo's
        # per-step prompts can be answered without a popup each time (see
        # _askpass_auto_answer). Wiped on rejection, on re-lock, after 30 idle
        # minutes and when NEXIS closes. Never written to disk or logged.
        self._sudo_secret = None
        self._sudo_secret_lock = threading.Lock()
        self._sudo_last_auto = None
        self._sudo_secret_used = 0.0
        self._sudo_idle_timer = 0
        self._setup_sudo_askpass()
        # ── New v9.0 state ──────────────────────────────────────────────────
        self._history: list[dict] = []        # package history log
        self._undo_stack: list[dict] = []     # undo/restore operations
        self._active_proc = None              # current running subprocess
        self._task_cancelled = False          # cancel flag for background tasks

        # CSS
        self._boot_step("Loading styles…", 0.12)
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        # Root
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        # AdwApplicationWindow doesn't support set_titlebar() — Adwaita
        # manages the titlebar area itself via Adw.ToolbarView. A thin,
        # mostly-empty HeaderBar goes in add_top_bar() purely so the WM has
        # a real titlebar to drag/resize from and to draw the window
        # buttons in. The actual WIT banner content is a plain Box appended
        # to root below it, exactly like the original design.
        toolbar_view = Adw.ToolbarView()
        toolbar_view.add_top_bar(self._build_headerbar())
        toolbar_view.set_content(root)
        self.set_content(toolbar_view)

        self._boot_step("Building interface…", 0.22)
        root.append(self._build_header())
        root.append(self._build_sudo_bar())
        # sudo warning — shown when yay is missing AND sudo not authenticated
        self._sudo_warning_bar = self._build_sudo_warning()
        root.append(self._sudo_warning_bar)
        self._yay_banner = self._build_yay_banner()
        root.append(self._yay_banner)

        # Download progress banner — big, fixed, under the header. Shown only
        # while an app install / batch install is running.
        self._download_banner = self._build_download_banner()
        root.append(self._download_banner)

        # Undo bar (hidden until an undoable action runs)
        self._undo_bar = self._build_undo_bar()
        root.append(self._undo_bar)

        # ── Body: sidebar + stack side by side ─────────────────────────────
        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        body.set_vexpand(True)
        root.append(body)

        # Sidebar (left) — wrapped in a ScrolledWindow so its natural height
        # (search bar + Apps categories + SYSTEM + TOOLS groups) never forces
        # the whole window taller than the screen. A Paned lets the user drag
        # the divider to adjust the sidebar width.
        self._boot_step("Building sidebar…", 0.32)
        self._tab_row_widget = self._build_tab_row()
        sidebar_scroll = Gtk.ScrolledWindow()
        sidebar_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sidebar_scroll.set_vexpand(True)
        sidebar_scroll.set_child(self._tab_row_widget)

        # Stack wrapped in Gtk.Overlay (blocker only covers content area)
        self._stack = Gtk.Stack()
        self._stack.set_vexpand(True)
        self._stack.set_hexpand(True)
        self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._stack.set_transition_duration(160)

        self._stack_overlay = Gtk.Overlay()
        self._stack_overlay.set_vexpand(True)
        self._stack_overlay.set_hexpand(True)
        self._stack_overlay.set_child(self._stack)

        self._content_paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self._content_paned.set_wide_handle(True)
        self._content_paned.set_position(250)
        self._content_paned.set_start_child(sidebar_scroll)
        self._content_paned.set_end_child(self._stack_overlay)
        self._content_paned.set_vexpand(True)
        body.append(self._content_paned)

        self._yay_overlay_widget = self._build_yay_overlay()
        self._yay_overlay_widget.set_visible(False)
        self._stack_overlay.add_overlay(self._yay_overlay_widget)

        # sudo-required overlay — shown when action attempted without auth
        self._sudo_req_overlay = self._build_sudo_required_overlay()
        self._sudo_req_overlay.set_visible(False)
        self._stack_overlay.add_overlay(self._sudo_req_overlay)

        # uninstall sudo overlay — password + confirm/cancel
        self._uninstall_sudo_overlay = self._build_uninstall_sudo_overlay()
        self._uninstall_sudo_overlay.set_visible(False)
        self._stack_overlay.add_overlay(self._uninstall_sudo_overlay)

        # Page 1: Apps + Fixes (split)
        self._boot_step("Loading apps…", 0.42)
        self._stack.add_named(self._build_main_page(), "main")
        # Gaming and Windows Apps are now categories inside the unified
        # Apps page (Apps ▸ Gaming / Apps ▸ Windows Apps) instead of their
        # own standalone sidebar tabs — see APP_CATEGORIES.
        # Page 4: Screen / NVIDIA
        self._boot_step("Loading display tools…", 0.52)
        self._stack.add_named(self._build_screen_page(), "screen")
        # Page 5: Common Issues
        self._boot_step("Loading common fixes…", 0.58)
        self._stack.add_named(self._build_issues_page(), "issues")
        # Page 6: System (Drivers + Performance)
        self._boot_step("Loading system tools…", 0.64)
        self._stack.add_named(self._build_system_page(), "system")
        # Page 7: Advanced fixes
        self._boot_step("Loading advanced fixes…", 0.7)
        self._stack.add_named(self._build_advanced_page(), "advanced")
        # Page 8: Power management
        self._boot_step("Loading power options…", 0.75)
        self._stack.add_named(self._build_power_page(), "power")
        # Page 9: Package backup/restore
        self._boot_step("Loading package tools…", 0.79)
        self._stack.add_named(self._build_packages_page(), "packages")
        # Page 10: History
        self._boot_step("Loading history…", 0.83)
        self._stack.add_named(self._build_history_page(), "history")
        # Page 12: Update
        self._boot_step("Loading updates…", 0.87)
        self._stack.add_named(self._build_update_page(), "update")
        # Page 11: Diagnostics
        self._boot_step("Loading diagnostics…", 0.91)
        self._stack.add_named(self._build_diagnostics_page(), "diagnostics")
        self._boot_step("Loading recovery…", 0.95)
        self._stack.add_named(self._build_recovery_page(), "recovery")

        # Task manager bar (bottom, always visible when task runs)
        self._boot_step("Finishing up…", 0.97)
        self._task_bar = self._build_task_bar()
        root.append(self._task_bar)

        # ── Persistent terminal panel ─────────────────────────────────────
        # Keep the terminal in the window's normal layout so the page above
        # it gets a smaller viewport and can scroll without being covered.
        self._terminal_wrapper = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self._terminal_wrapper.set_margin_start(14); self._terminal_wrapper.set_margin_end(14)
        self._terminal_wrapper.append(self._build_terminal())
        self._terminal_wrapper.set_vexpand(False)
        root.append(self._terminal_wrapper)
        self._terminal_visible = True

        self._terminal_fab = Gtk.Button(label="⌨")
        self._terminal_fab.add_css_class("terminal-fab")
        self._terminal_fab.set_tooltip_text("Open terminal")
        self._terminal_fab.set_halign(Gtk.Align.END)
        self._terminal_fab.set_valign(Gtk.Align.END)
        self._terminal_fab.set_margin_end(18)
        self._terminal_fab.set_margin_bottom(18)
        self._terminal_fab.connect("clicked", self._on_toggle_terminal)
        self._terminal_fab.set_visible(False)
        self._stack_overlay.add_overlay(self._terminal_fab)

        # Boot
        self._install_shortcuts()
        self._boot_step("Ready", 1.0)
        self._booting = False
        for deferred in self._boot_deferred:
            GLib.idle_add(deferred)         # work that needs every page to exist
        self._boot_deferred = []
        self._boot_splash = None
        GLib.timeout_add(500, self._auto_check)
        GLib.idle_add(self._preload_icons)  # download app icons in background
        self.connect("close-request", self._on_close_request)

    # ─── Welcome dialog ───────────────────────────────────────────────────────
    def _maybe_show_welcome(self):
        flag = os.path.expanduser("~/.config/nexis/.welcomed")
        if not os.path.exists(flag):
            self._show_welcome_dialog()
            os.makedirs(os.path.dirname(flag), exist_ok=True, mode=0o700)
            fd = os.open(flag, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            os.close(fd)
        return False   # run once

    def _show_welcome_dialog(self):
        welcome_text = (
            "The CachyOS toolkit for apps, gaming, and system fixes.\n\n"
            "Get started:\n"
            "  1. Authenticate sudo in the bar at the top\n"
            "  2. Install yay if the banner appears\n"
            "  3. Pick apps or run a fix — the terminal shows everything live\n"
            "  4. Check History tab to review past operations\n"
            "  5. Use Diagnostics to generate a full system report"
        )
        dlg = Adw.AlertDialog.new(f"Welcome to NEXIS v{NEXIS_APP_VERSION}", "")
        dlg.set_extra_child(self._selectable_popup_text(welcome_text))
        dlg.add_response("ok", "Let's go!")
        dlg.add_response("recovery", "⛑  Setup Recovery System")
        dlg.set_response_appearance("recovery", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("ok")
        dlg.set_close_response("ok")
        dlg.connect("response", self._on_welcome_response)
        self._present_modal_popup(dlg)

    def _on_welcome_response(self, dlg, response):
        if response == "recovery":
            # Switch to Recovery tab and open installer
            GLib.idle_add(self._open_recovery_installer_from_welcome)

    def _open_recovery_installer_from_welcome(self):
        self._switch_tab("recovery")
        GLib.timeout_add(300, lambda: self._show_recovery_install_overlay() or False)
        return False

    # ─── Header ───────────────────────────────────────────────────────────────
    def _build_headerbar(self):
        # ── Thin, mostly-empty GTK HeaderBar. This is what gives the window
        #    manager a real titlebar to grab for moving/resizing from the
        #    top edge, and it's where the WM draws minimize/maximize/close.
        #    We deliberately do NOT put our big custom box in here as a
        #    title widget — GTK treats any title widget as an interactive
        #    child, which eats the drag/resize area and breaks the
        #    spacing/look of the headerbar. The actual WIT banner content
        #    lives in its own plain Box appended below, like before.
        #    IMPORTANT: no title widget is set at all (not even an empty
        #    Label) — on Wayland, any widget occupying that area can
        #    intercept the button-press event needed to start a CSD
        #    drag/resize, even if it shows the right resize cursor.
        headerbar = Gtk.HeaderBar()
        headerbar.set_show_title_buttons(True)   # minimize / maximize / close
        headerbar.add_css_class("nexis-headerbar")
        return headerbar

    def _present_modal_popup(self, popup):
        """Present an in-window modal popup."""
        popup.present(self)
        GLib.timeout_add(120, self._clear_popup_text_selection, popup.get_extra_child())

    @staticmethod
    def _clear_popup_text_selection(widget):
        if widget is None:
            return False
        if isinstance(widget, Gtk.Label):
            if widget.get_selectable():
                widget.select_region(0, 0)
            return False
        if isinstance(widget, (Gtk.Button, Gtk.Entry, Gtk.PasswordEntry, Gtk.CheckButton)):
            return False
        child = widget.get_first_child()
        while child:
            NEXISWindow._clear_popup_text_selection(child)
            child = child.get_next_sibling()
        return False

    @staticmethod
    def _selectable_popup_text(text):
        label = Gtk.Label(label=text, xalign=0, wrap=True, selectable=True)
        label.set_hexpand(True)
        label.set_max_width_chars(72)
        return label

    @staticmethod
    def _make_popup_text_selectable(widget):
        if isinstance(widget, Gtk.Label):
            widget.set_selectable(True)
            return
        if isinstance(widget, (Gtk.Button, Gtk.Entry, Gtk.PasswordEntry, Gtk.CheckButton)):
            return
        child = widget.get_first_child()
        while child:
            NEXISWindow._make_popup_text_selectable(child)
            child = child.get_next_sibling()

    def _build_header(self):
        hdr = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        hdr.add_css_class("nexis-header")
        hdr.set_hexpand(True)

        content_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        content_row.set_hexpand(True)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        left.set_hexpand(True)
        left.set_valign(Gtk.Align.CENTER)
        wm_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        wm_row.set_halign(Gtk.Align.START)
        wm = Gtk.Label(label="NEXIS")
        wm.add_css_class("nexis-wordmark"); wm.set_halign(Gtk.Align.START)
        cursor = Gtk.Label(label="█")
        cursor.add_css_class("nexis-cursor"); cursor.set_halign(Gtk.Align.START)
        cursor.set_valign(Gtk.Align.END)
        wm_row.append(wm); wm_row.append(cursor)
        # One compact line instead of four stacked ones (saves ~45px of height)
        meta_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        meta_row.set_halign(Gtk.Align.START)
        for index, (text, css_class) in enumerate((
                ("CACHY OS TOOLKIT", "nexis-tagline"), (f"v{NEXIS_APP_VERSION}", "nexis-version"),
                ("DEV: yolarch / yolan", "nexis-version"), ("IG: @z7.nv", "nexis-version"))):
            if index:
                dot = Gtk.Label(label="·"); dot.add_css_class("nexis-version")
                meta_row.append(dot)
            item = Gtk.Label(label=text); item.add_css_class(css_class)
            meta_row.append(item)
        left.append(wm_row); left.append(meta_row)
        content_row.append(left)

        right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,
                        spacing=10, halign=Gtk.Align.END, valign=Gtk.Align.CENTER)

        self.yay_badge = Gtk.Label(label="Checking yay…")
        self.yay_badge.add_css_class("badge-checking")
        right.append(self.yay_badge)
        chk = Gtk.Button(label="Re-check")
        chk.add_css_class("check-btn")
        chk.set_tooltip_text("Check again whether yay (the AUR helper) is installed")
        chk.connect("clicked", lambda _: self._check_yay(show_popup=True))
        right.append(chk)

        # ── About button ──
        about_btn = Gtk.Button(label="ℹ")
        about_btn.add_css_class("about-btn")
        about_btn.set_tooltip_text("About & Uninstall")
        about_btn.connect("clicked", self._show_about_dialog)
        about_btn.set_valign(Gtk.Align.CENTER)
        right.append(about_btn)

        content_row.append(right)
        hdr.append(content_row)
        accent = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        accent.add_css_class("nexis-header-accent")
        accent.set_hexpand(True)
        hdr.append(accent)
        return hdr

    # ─── sudo bar ─────────────────────────────────────────────────────────────
    def _build_sudo_bar(self):
        self._sudo_bar_box = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self._sudo_bar_box.add_css_class("sudo-bar")

        Gtk.Label(label="🔑")   # just for spacing — appended below
        lock = Gtk.Label(label="🔑")
        lock.set_margin_end(2)
        lbl = Gtk.Label(label="Root access required:")
        lbl.add_css_class("sudo-label")

        self._sudo_entry = Gtk.Entry()
        self._sudo_entry.add_css_class("sudo-entry")
        self._sudo_entry.set_placeholder_text("sudo password…")
        self._sudo_entry.set_visibility(False)
        self._sudo_entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        self._sudo_entry.set_input_hints(Gtk.InputHints.NO_SPELLCHECK | Gtk.InputHints.PRIVATE)
        self._sudo_entry.connect("activate", self._on_sudo_submit)
        self._sudo_entry.set_icon_from_icon_name(
            Gtk.EntryIconPosition.SECONDARY, "view-reveal-symbolic")
        self._sudo_entry.set_icon_tooltip_text(
            Gtk.EntryIconPosition.SECONDARY, "Show / hide password")
        self._sudo_entry.connect(
            "icon-press",
            lambda e, _pos: e.set_visibility(not e.get_visibility()))

        self._sudo_auth_btn = Gtk.Button(label="Authenticate")
        self._sudo_auth_btn.add_css_class("sudo-btn")
        self._sudo_auth_btn.connect("clicked", self._on_sudo_submit)

        self._sudo_status = Gtk.Label(label="🔒  Actions unlock after you authenticate")
        self._sudo_status.add_css_class("sudo-label")
        self._sudo_status.set_hexpand(True)
        self._sudo_status.set_halign(Gtk.Align.END)

        # Spinner — shown during password check
        self._sudo_spinner = Gtk.Spinner()
        self._sudo_spinner.add_css_class("sudo-spinner")
        self._sudo_spinner.set_visible(False)

        self._sudo_bar_box.append(lock)
        self._sudo_bar_box.append(lbl)
        self._sudo_bar_box.append(self._sudo_entry)
        self._sudo_bar_box.append(self._sudo_auth_btn)
        self._sudo_bar_box.append(self._sudo_spinner)
        self._sudo_bar_box.append(self._sudo_status)
        return self._sudo_bar_box

    # ─── yay banner ───────────────────────────────────────────────────────────
    def _build_yay_banner(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        bar.add_css_class("yay-missing-bar")
        bar.set_visible(False)

        warn = Gtk.Label(
            label="⚠  yay is not installed — install it automatically to unlock the app installer.")
        warn.add_css_class("yay-missing-label")
        warn.set_hexpand(True); warn.set_halign(Gtk.Align.START)

        self._yay_install_btn = Gtk.Button(label="Install yay")
        self._yay_install_btn.add_css_class("yay-install-btn")
        self._yay_install_btn.connect("clicked", self._on_install_yay)
        self._gate_sudo_button(self._yay_install_btn)

        self._yay_spinner = Gtk.Spinner()
        self._yay_spinner.add_css_class("yay-spinner")
        self._yay_spinner.set_visible(False)

        bar.append(warn); bar.append(self._yay_spinner); bar.append(self._yay_install_btn)
        return bar

    # ─── Download progress banner ──────────────────────────────────────────
    # Big, fixed banner right under the header. Shown only while an app
    # download/install is running (single app = pulsing/indeterminate,
    # batch install = determinate fill with live "x / total" count).
    def _build_download_banner(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        bar.add_css_class("download-banner")
        bar.set_visible(False)

        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        icon = Gtk.Label(label="⬇")
        icon.add_css_class("download-banner-icon")

        self._download_title = Gtk.Label(label="Downloading…")
        self._download_title.add_css_class("download-banner-title")
        self._download_title.set_halign(Gtk.Align.START)
        self._download_title.set_hexpand(True)

        self._download_count = Gtk.Label(label="")
        self._download_count.add_css_class("download-banner-count")

        top_row.append(icon)
        top_row.append(self._download_title)
        top_row.append(self._download_count)
        bar.append(top_row)

        self._download_progress = Gtk.ProgressBar()
        self._download_progress.add_css_class("download-progress")
        self._download_progress.set_show_text(False)
        bar.append(self._download_progress)

        self._download_pulse_id = None
        return bar

    def _show_download_banner(self, title: str, determinate: bool, total: int = 0):
        """Reveal the banner. determinate=False -> smooth pulsing animation
        (used for single-app installs where step count is unknown)."""
        # Every operation starts from a known state, including one that follows
        # a failed or cancelled operation.
        self._stop_download_pulse()
        self._download_title.set_label(title)
        self._download_progress.remove_css_class("download-progress-indeterminate")
        if determinate:
            self._download_count.set_label(f"0 / {total}")
            self._download_progress.set_fraction(0.0)
        else:
            self._download_count.set_label("")
            self._download_progress.add_css_class("download-progress-indeterminate")
            self._download_progress.set_fraction(0.0)
            self._start_download_pulse()
        self._download_banner.set_visible(True)
        self._download_banner.add_css_class("download-banner-in")

    def _start_download_pulse(self):
        self._stop_download_pulse()
        def _pulse():
            if not self._download_banner.get_visible():
                return False
            self._download_progress.pulse()
            return True
        self._download_pulse_id = GLib.timeout_add(80, _pulse)

    def _stop_download_pulse(self):
        if self._download_pulse_id is not None:
            try:
                GLib.source_remove(self._download_pulse_id)
            except Exception:
                pass
            self._download_pulse_id = None

    def _update_download_progress(self, done_count: int, total: int):
        frac = done_count / total if total else 0.0
        self._download_progress.set_fraction(frac)
        self._download_count.set_label(f"{done_count} / {total}")

    def _finish_download_banner(self, success: bool = True):
        self._stop_download_pulse()
        self._download_progress.remove_css_class("download-progress-indeterminate")
        self._download_progress.set_fraction(1.0)
        self._download_count.set_label("")
        self._download_title.set_label("Done!" if success else "Finished with errors")
        GLib.timeout_add_seconds(2, self._hide_download_banner)

    def _hide_download_banner(self):
        self._stop_download_pulse()
        self._download_banner.set_visible(False)
        self._download_banner.remove_css_class("download-banner-in")
        self._download_progress.set_fraction(0.0)
        self._download_count.set_label("")
        return False


    # ─── sudo warning bar (shown when yay missing + not authenticated) ────────
    def _build_sudo_warning(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        bar.add_css_class("sudo-warning-bar")
        bar.set_visible(False)

        icon = Gtk.Label(label="🔐")
        lbl = Gtk.Label(
            label="Sudo authentication required to install yay — "
                  "enter your password in the bar above first.")
        lbl.add_css_class("sudo-warning-label")
        lbl.set_hexpand(True)
        lbl.set_halign(Gtk.Align.START)

        bar.append(icon)
        bar.append(lbl)
        return bar

    def _show_sudo_warning(self, visible: bool):
        if hasattr(self, "_sudo_warning_bar"):
            self._sudo_warning_bar.set_visible(visible and not self.sudo_ok)

    # ─── yay-required overlay (blocks all UI until yay installed) ────────────
    def _build_uninstall_sudo_overlay(self):
        """Overlay for sudo auth before uninstalling — with verify + Continue/Cancel."""
        overlay = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        overlay.add_css_class("uninstall-sudo-overlay")
        overlay.set_hexpand(True); overlay.set_vexpand(True)

        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        center.set_halign(Gtk.Align.CENTER); center.set_valign(Gtk.Align.CENTER)
        center.set_hexpand(True); center.set_vexpand(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.add_css_class("uninstall-sudo-box"); box.set_halign(Gtk.Align.CENTER)

        self._uninstall_overlay_icon = Gtk.Label(label="🗑️")
        self._uninstall_overlay_icon.add_css_class("uninstall-sudo-icon")
        self._uninstall_overlay_icon.set_halign(Gtk.Align.CENTER)

        self._uninstall_overlay_title = Gtk.Label(label="Confirm Uninstall")
        self._uninstall_overlay_title.add_css_class("uninstall-sudo-title")
        self._uninstall_overlay_title.set_halign(Gtk.Align.CENTER)

        self._uninstall_overlay_body = Gtk.Label(label="Enter your sudo password to continue.")
        self._uninstall_overlay_body.add_css_class("uninstall-sudo-body")
        self._uninstall_overlay_body.set_halign(Gtk.Align.CENTER)
        self._uninstall_overlay_body.set_justify(Gtk.Justification.CENTER)

        self._uninstall_sudo_entry = Gtk.Entry()
        self._uninstall_sudo_entry.add_css_class("uninstall-sudo-entry")
        self._uninstall_sudo_entry.set_placeholder_text("sudo password…")
        self._uninstall_sudo_entry.set_visibility(False)
        self._uninstall_sudo_entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        self._uninstall_sudo_entry.set_input_hints(Gtk.InputHints.NO_SPELLCHECK | Gtk.InputHints.PRIVATE)
        self._uninstall_sudo_entry.set_halign(Gtk.Align.CENTER)
        self._uninstall_sudo_entry.set_hexpand(False)
        self._uninstall_sudo_entry.set_size_request(300, -1)
        self._uninstall_sudo_entry.connect("activate", self._on_uninstall_sudo_submit)

        self._uninstall_err_lbl = Gtk.Label(label="")
        self._uninstall_err_lbl.add_css_class("uninstall-sudo-err")
        self._uninstall_err_lbl.set_halign(Gtk.Align.CENTER)
        self._uninstall_err_lbl.set_visible(False)

        # Spinner
        self._uninstall_sudo_spinner = Gtk.Spinner()
        self._uninstall_sudo_spinner.set_halign(Gtk.Align.CENTER)
        self._uninstall_sudo_spinner.set_visible(False)

        # Buttons row
        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        btn_row.set_halign(Gtk.Align.CENTER)

        self._uninstall_continue_btn = Gtk.Button(label="Continue Uninstalling")
        self._uninstall_continue_btn.add_css_class("uninstall-confirm-btn")
        self._uninstall_continue_btn.set_sensitive(False)
        self._uninstall_continue_btn.connect("clicked", self._on_uninstall_sudo_submit)

        cancel_btn = Gtk.Button(label="Cancel")
        cancel_btn.add_css_class("uninstall-cancel-btn")
        cancel_btn.connect("clicked", self._dismiss_uninstall_sudo_overlay)

        btn_row.append(cancel_btn)
        btn_row.append(self._uninstall_continue_btn)

        box.append(self._uninstall_overlay_icon)
        box.append(self._uninstall_overlay_title)
        box.append(self._uninstall_overlay_body)
        box.append(self._uninstall_sudo_entry)
        box.append(self._uninstall_err_lbl)
        box.append(self._uninstall_sudo_spinner)
        box.append(btn_row)
        center.append(box); overlay.append(center)
        self._make_popup_text_selectable(overlay)

        # Enable continue button when entry has text
        def _on_uninstall_entry_changed(entry):
            self._uninstall_continue_btn.set_sensitive(bool(entry.get_text()))
        self._uninstall_sudo_entry.connect("changed", _on_uninstall_entry_changed)

        return overlay

    # pending uninstall action stored while overlay is shown
    _uninstall_pending_action = None

    def _show_uninstall_sudo_overlay(self, app_name: str, on_confirm):
        """Show overlay and store the callback to run after auth.
        If the main sudo session is already active, skip the password field."""
        self._uninstall_pending_action = on_confirm
        self._uninstall_overlay_title.set_label(f"Uninstall {app_name}?")

        session_live = getattr(self, "sudo_ok", False)

        if session_live:
            # Session is already authenticated — just ask for confirmation,
            # no need to re-enter the password.
            self._uninstall_overlay_body.set_label(
                f"This will permanently remove {app_name} from your system.\n"
                "Your sudo session is active — press Continue to confirm."
            )
            self._uninstall_sudo_entry.set_visible(False)
            self._uninstall_continue_btn.set_sensitive(True)
        else:
            # No active session — ask for the password.
            self._uninstall_overlay_body.set_label(
                f"This will permanently remove {app_name} from your system.\n"
                "Enter your sudo password to confirm."
            )
            self._uninstall_sudo_entry.set_visible(True)
            self._uninstall_sudo_entry.set_text("")
            self._uninstall_continue_btn.set_sensitive(False)

        self._uninstall_err_lbl.set_label(""); self._uninstall_err_lbl.set_visible(False)
        self._search_entry.set_sensitive(False)
        self._uninstall_sudo_overlay.set_visible(True)
        GLib.timeout_add(120, self._clear_popup_text_selection, self._uninstall_sudo_overlay)
        if not session_live:
            GLib.timeout_add(100, self._uninstall_sudo_entry.grab_focus)

    def _dismiss_uninstall_sudo_overlay(self, _=None):
        self._uninstall_sudo_overlay.set_visible(False)
        self._uninstall_sudo_entry.set_text("")
        self._uninstall_pending_action = None
        # Re-enable search entry
        self._search_entry.set_sensitive(True)

    def _on_uninstall_sudo_submit(self, _):
        # If the session is already live (password entry hidden), just run the action
        if getattr(self, "sudo_ok", False):
            self._uninstall_sudo_overlay.set_visible(False)
            self._search_entry.set_sensitive(True)
            if self._uninstall_pending_action:
                self._uninstall_pending_action()
                self._uninstall_pending_action = None
            return

        password = self._uninstall_sudo_entry.get_text()
        if not password: return
        self._uninstall_sudo_entry.set_sensitive(False)
        self._uninstall_continue_btn.set_sensitive(False)
        self._uninstall_err_lbl.set_visible(False)
        self._uninstall_sudo_spinner.set_visible(True)
        self._uninstall_sudo_spinner.start()
        threading.Thread(
            target=self._uninstall_sudo_verify_thread,
            args=(password,), daemon=True
        ).start()

    def _uninstall_sudo_verify_thread(self, password):
        ok, detail = self._verify_sudo_password(password)
        GLib.idle_add(self._apply_uninstall_sudo_result, ok, detail)

    def _apply_uninstall_sudo_result(self, ok, detail=""):
        self._uninstall_sudo_spinner.stop()
        self._uninstall_sudo_spinner.set_visible(False)
        self._uninstall_sudo_entry.set_text("")
        self._uninstall_sudo_entry.set_sensitive(True)
        self._uninstall_sudo_entry.set_visible(True)  # restore for next use

        if ok:
            # Register with the main sudo session so terminal actions reuse it.
            self.sudo_ok = True
            self._ever_authed = True
            self._sudo_status.set_label("✔  Authenticated")
            self._sudo_bar_box.remove_css_class("sudo-bar")
            self._sudo_bar_box.add_css_class("sudo-bar-authed")
            self._sudo_entry.set_sensitive(False)
            self._sudo_auth_btn.set_sensitive(False)

            # Run the pending uninstall action (session is now live for _run_in_terminal)
            self._uninstall_sudo_overlay.set_visible(False)
            self._search_entry.set_sensitive(True)
            if self._uninstall_pending_action:
                self._uninstall_pending_action()
                self._uninstall_pending_action = None
        else:
            short_detail = " ".join((detail or "").split())[:160]
            self._uninstall_err_lbl.set_label(
                "❌ Authentication failed" +
                (f": {short_detail}" if short_detail else " — try again"))
            self._uninstall_err_lbl.set_visible(True)
            self._uninstall_continue_btn.set_sensitive(False)
            GLib.idle_add(self._uninstall_sudo_entry.grab_focus)

    def _build_sudo_required_overlay(self):
        """Overlay shown when user tries any action without sudo auth."""
        overlay = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        overlay.add_css_class("sudo-required-overlay")
        overlay.set_hexpand(True)
        overlay.set_vexpand(True)

        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        center.set_halign(Gtk.Align.CENTER)
        center.set_valign(Gtk.Align.CENTER)
        center.set_hexpand(True)
        center.set_vexpand(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.add_css_class("sudo-required-box")
        box.set_halign(Gtk.Align.CENTER)

        icon = Gtk.Label(label="🔒")
        icon.add_css_class("sudo-required-icon")
        icon.set_halign(Gtk.Align.CENTER)

        title = Gtk.Label(label="Authentication Required")
        title.add_css_class("sudo-required-title")
        title.set_halign(Gtk.Align.CENTER)

        body = Gtk.Label(
            label="You need to authenticate with your\n"
                  "sudo password before running any operation.\n\n"
                  "All installs, fixes, and updates require\n"
                  "root access to modify your system."
        )
        body.add_css_class("sudo-required-body")
        body.set_halign(Gtk.Align.CENTER)
        body.set_justify(Gtk.Justification.CENTER)

        arrow = Gtk.Label(label="↑  Enter your password in the sudo bar above  ↑")
        arrow.add_css_class("sudo-required-arrow")
        arrow.set_halign(Gtk.Align.CENTER)

        dismiss_btn = Gtk.Button(label="Got it — enter password now")
        dismiss_btn.add_css_class("sudo-required-btn")
        dismiss_btn.set_halign(Gtk.Align.CENTER)
        dismiss_btn.connect("clicked", self._dismiss_sudo_overlay)

        box.append(icon)
        box.append(title)
        box.append(body)
        box.append(arrow)
        box.append(dismiss_btn)
        center.append(box)
        overlay.append(center)
        self._make_popup_text_selectable(overlay)
        return overlay

    def _show_sudo_required_overlay(self):
        """Show the sudo-required overlay over the content stack."""
        if hasattr(self, "_sudo_req_overlay"):
            self._sudo_req_overlay.set_visible(True)
            GLib.timeout_add(120, self._clear_popup_text_selection, self._sudo_req_overlay)
            # Focus the sudo entry so user can type immediately
            GLib.idle_add(lambda: (self._sudo_entry.grab_focus(), False)[1])

    def _dismiss_sudo_overlay(self, _=None):
        """Hide the sudo-required overlay."""
        if hasattr(self, "_sudo_req_overlay"):
            self._sudo_req_overlay.set_visible(False)
        GLib.idle_add(lambda: (self._sudo_entry.grab_focus(), False)[1])

    def _build_yay_overlay(self):
        """Full-screen overlay that blocks all interaction until yay is ready."""
        overlay = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        overlay.add_css_class("yay-overlay")
        overlay.set_hexpand(True)
        overlay.set_vexpand(True)

        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        center.set_halign(Gtk.Align.CENTER)
        center.set_valign(Gtk.Align.CENTER)
        center.set_hexpand(True)
        center.set_vexpand(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.add_css_class("yay-overlay-box")
        box.set_halign(Gtk.Align.CENTER)

        icon = Gtk.Label(label="⚠️")
        icon.add_css_class("yay-overlay-icon")
        icon.set_halign(Gtk.Align.CENTER)

        title = Gtk.Label(label="yay is required")
        title.add_css_class("yay-overlay-title")
        title.set_halign(Gtk.Align.CENTER)
        self._yay_overlay_title = title

        body = Gtk.Label(
            label="yay (AUR helper) must be installed\n"
                  "before you can use any feature in NEXIS.\n\n"
                  "1. Enter your sudo password above\n"
                  "2. Click \"Install yay\" in the top-right corner"
        )
        body.add_css_class("yay-overlay-body")
        body.set_halign(Gtk.Align.CENTER)
        body.set_justify(Gtk.Justification.CENTER)
        body.set_wrap(True); body.set_max_width_chars(58)
        self._yay_overlay_body = body

        arrow = Gtk.Label(label="↑  Click  \"Install yay\"  in the top-right corner  ↑")
        arrow.add_css_class("yay-overlay-arrow")
        arrow.set_halign(Gtk.Align.CENTER)
        self._yay_overlay_arrow = arrow

        install_btn = Gtk.Button(label="Install yay now")
        install_btn.add_css_class("yay-overlay-btn")
        install_btn.set_halign(Gtk.Align.CENTER)
        install_btn.connect("clicked", self._on_install_yay)
        self._yay_overlay_install_btn = self._gate_sudo_button(install_btn)

        skip_btn = Gtk.Button(label="Continue without yay (limited mode)")
        skip_btn.add_css_class("yay-overlay-skip")
        skip_btn.set_halign(Gtk.Align.CENTER)
        skip_btn.connect("clicked", self._on_limited_mode)
        self._yay_overlay_skip_btn = skip_btn

        box.append(icon)
        box.append(title)
        box.append(body)
        box.append(arrow)
        box.append(install_btn)
        box.append(skip_btn)
        center.append(box)
        overlay.append(center)
        self._make_popup_text_selectable(overlay)
        return overlay

    def _require_sudo(self) -> bool:
        """Require this app's auth flag; each sudo command handles ticket expiry."""
        # Do not probe with `sudo -n -v` here. Sudo may scope timestamps to a
        # particular TTY, while the auth bar and command runner use different
        # PTYs. A valid password can therefore appear invalid to that probe.
        if self.sudo_ok:
            return True
        self._show_sudo_required_overlay()
        return False

    def _refresh_package_action_sensitivity(self):
        """Only enable install/update actions when yay and sudo are ready."""
        ready = self.yay_ok and self.sudo_ok
        for btn, condition in self._sudo_gated_buttons:
            allowed = condition() if condition else True
            btn.set_sensitive(self.sudo_ok and allowed)
        for btn in (*self._app_btns.values(), *self._win_btns.values()):
            if btn.get_label() in ("Installed", "…", "Installing…"):
                btn.set_sensitive(False)
            else:
                btn.set_sensitive(ready)

        for btn in self._app_reinstall_btns.values():
            btn.set_sensitive(ready and btn.get_visible())
        for btn in self._app_uninstall_btns.values():
            btn.set_sensitive(ready and btn.get_visible())

        for pkg, btn in self._update_btns.items():
            version_lbl = self._update_version_lbls.get(pkg)
            installed = bool(version_lbl and version_lbl.get_label().startswith("installed:"))
            busy_or_done = btn.get_label() in ("…", "✔ Done")
            btn.set_sensitive(ready and installed and not busy_or_done)

        for name in ("_gaming_batch_btn", "_tools_batch_btn"):
            btn = getattr(self, name, None)
            if btn is not None:
                btn.set_sensitive(ready and not self._running)

        update_all = getattr(self, "_update_all_btn", None)
        if update_all is not None:
            update_all.set_sensitive(
                ready and not self._running and
                any(btn.get_sensitive() for btn in self._update_btns.values())
            )

    def _gate_sudo_button(self, btn, condition=None):
        """Register an action button that stays disabled without sudo auth."""
        self._sudo_gated_buttons.append((btn, condition))
        allowed = condition() if condition else True
        btn.set_sensitive(self.sudo_ok and allowed)
        return btn

    def _lock_ui(self):
        """Block all content — overlay covers only the stack, sudo bar stays usable."""
        self._ui_locked = True
        focus = self.get_focus()
        if focus is not None and focus.is_ancestor(self._tab_row_widget):
            self.set_focus(None)        # don't disable a widget that still holds the focus
        self._tab_row_widget.set_sensitive(False)
        self._configure_yay_overlay()
        self._yay_overlay_widget.set_visible(True)
        GLib.timeout_add(120, self._clear_popup_text_selection, self._yay_overlay_widget)
        # Also show sudo warning if not yet authenticated (it talks about installing
        # yay, which is pointless on a system without pacman)
        if not self.sudo_ok and self._pacman_available:
            self._show_sudo_warning(True)

    def _configure_yay_overlay(self):
        """Word the 'yay is required' screen for this machine."""
        if self._pacman_available:
            self._yay_overlay_title.set_label("yay is required")
            self._yay_overlay_body.set_label(
                "yay (AUR helper) must be installed to install and update apps.\n\n"
                "1. Enter your sudo password above\n"
                "2. Click \"Install yay\" in the top-right corner\n\n"
                "Or continue without it: display, power, services, diagnostics and\n"
                "other system tools still work, and app features stay switched off.")
            self._yay_overlay_arrow.set_visible(True)
            self._yay_overlay_install_btn.set_visible(True)
        else:
            self._yay_overlay_title.set_label("This isn't an Arch-based system")
            self._yay_overlay_body.set_label(
                "NEXIS is built for CachyOS and other Arch-based systems, and the\n"
                "package manager (pacman) was not found on this computer.\n\n"
                "Installing apps, updates and package-based fixes are unavailable here.\n"
                "The rest of the toolkit (display, power, services, diagnostics,\n"
                "history) still works. Features that need a missing tool will tell\n"
                "you what to install.")
            self._yay_overlay_arrow.set_visible(False)
            self._yay_overlay_install_btn.set_visible(False)

    def _on_limited_mode(self, _btn=None):
        """Let the user in without yay: package features stay off, the rest works."""
        self._limited_mode = True
        self._unlock_ui()
        self._yay_banner.set_visible(self._pacman_available)
        self.yay_badge.set_label("  limited mode" if self._pacman_available else "  no pacman")
        self._term_write(
            "Limited mode: app install/update features are off"
            + (" until yay is installed" if self._pacman_available else " (pacman not found)")
            + ". Everything else works.\n", "info")
        self._term_write("$ ", "prompt")
        self._refresh_package_action_sensitivity()

    def _unlock_ui(self):
        """Hide overlay and reveal the full UI."""
        self._ui_locked = False
        self._yay_overlay_widget.set_visible(False)
        self._tab_row_widget.set_sensitive(True)
        self._show_sudo_warning(False)


    # ─── Global search index ──────────────────────────────────────────────────
    # Builds ONE flat list covering everything searchable in the whole app:
    # apps, gaming apps, windows apps, tools, drivers, services, fixes, and
    # the section/tab names themselves. Each entry knows which sidebar page
    # it belongs to, so a search result can jump straight there.
    def _build_global_search_index(self):
        index = []

        def add(name, desc, icon, category, page_id, app_category=None):
            index.append({
                "name": name, "desc": desc or "", "icon": icon or "•",
                "category": category, "page_id": page_id,
                "app_category": app_category,
            })

        # ── Apps (main page) ────────────────────────────────────────────────
        for app in APPS:
            add(app["name"], app.get("desc", ""), app.get("icon"), "App", "main",
                app_category=app.get("category"))

        # ── Gaming apps (now part of the unified Apps page) ────────────────
        for app in GAMING_APPS:
            add(app["name"], app.get("desc", ""), app.get("icon"), "Gaming", "main",
                app_category=app.get("category"))

        # ── Windows apps (Wine/Proton) — also part of the unified Apps page ─
        for app in WINDOWS_APPS:
            add(app["name"], app.get("desc", ""), app.get("icon"), "Windows App", "main",
                app_category=app.get("category"))

        # ── Tools (Packages page) ───────────────────────────────────────────
        for tool in TOOLS:
            add(tool["name"], "Useful tool", tool.get("icon"), "Tool", "packages")

        # ── GPU drivers (Screen page) ───────────────────────────────────────
        for drv in DRIVERS:
            add(drv["name"], drv.get("desc", ""), drv.get("icon"), "Driver", "screen")

        # ── Services (System page) ──────────────────────────────────────────
        for svc in SERVICES:
            add(svc["name"], svc.get("desc", ""), svc.get("icon"), "Service", "system")

        # ── Fixes — map each ALL_FIXES entry to the page it appears on ─────
        fix_page_map = {
            "bluetooth": "advanced", "wifi": "advanced",
            "clean_cache": "advanced", "full_update": "advanced",
            "advanced_cleanup": "advanced",
            "nvidia_drm": "screen", "screen_tearing": "screen",
            "max_refresh_rate": "screen", "secure_boot_warning": "screen",
            "no_sound": "advanced", "sound_stuttering": "advanced",
            "boot_issues": "advanced", "wrong_clock": "advanced",
            "printer": "advanced",
            "tlp": "power", "auto_cpufreq": "power",
            "wifi_advanced": "advanced", "bluetooth_advanced": "advanced",
        }
        for key, fix in ALL_FIXES.items():
            page_id = fix_page_map.get(key, "advanced")
            add(fix["name"], fix.get("desc", ""), fix.get("icon"), "Fix", page_id)

        # ── Sections / tabs themselves ──────────────────────────────────────
        # Gaming and Windows Apps route to the "main" Apps page with their
        # matching category pre-selected, since they're no longer separate
        # stack pages.
        section_names = [
            ("main",        "📦", "Apps",                     "Install everyday apps",       None),
            ("main",        "🎮", "Gaming",                    "Gaming platforms & tools",    "gaming"),
            ("main",        "🪟", "Windows Apps",               "Wine / Proton compatibility", "windows"),
            ("advanced",    "🔧", "Advanced System Fixing",     "All system fixes in one place", None),
            ("system",      "⚙️", "System",                    "Services & performance",      None),
            ("power",       "🔋", "Power",                     "Battery & power tuning",      None),
            ("screen",      "🖥️", "Screen",                    "GPU drivers & display fixes", None),
            ("update",      "🔄", "Update Apps",                "Update installed packages",   None),
            ("packages",    "💾", "Packages",                  "Useful helper tools",         None),
            ("history",     "📋", "History",                   "Package install history",     None),
            ("diagnostics", "🩺", "Diagnostics",                "System diagnostics",          None),
        ]
        for page_id, icon, name, desc, app_cat in section_names:
            add(name, desc, icon, "Section", page_id, app_category=app_cat)

        return index

    def _global_search_matches(self, query):
        q = query.strip().lower()
        if not q:
            return []
        results = []
        for item in self._search_index:
            if q in item["name"].lower() or q in item["desc"].lower() or q in item["category"].lower():
                results.append(item)
        return results[:12]

    # ─── Sidebar navigation ───────────────────────────────────────────────────
    def _build_tab_row(self):
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        sidebar.add_css_class("sidebar")
        self._tab_btns = {}
        self._cat_btns = {}
        self._apps_active_category = "all"
        self._search_index = self._build_global_search_index()
        sidebar.append(self._build_global_search_widget())

        groups = [
            ("SYSTEM", [
                ("advanced", "🔧  Advanced System Fixing"),
                ("system",   "⚙️  System"),
                ("power",    "🔋  Power"),
                ("screen",   "🖥️  Screen"),
            ]),
            ("TOOLS", [
                ("packages",    "💾  Packages"),
                ("history",     "📋  History"),
                ("diagnostics", "🩺  Diagnostics"),
                ("recovery",    "⛑️  Recovery System"),
            ]),
        ]

        # ── "Apps" section header + its own category sub-menu ────────────────
        # "Apps" is a plain (non-clickable) section title. Under it sit "All"
        # plus one entry per APP_CATEGORIES item — each one switches to the
        # "main" page AND narrows the app grid down to that category.
        apps_group_lbl = Gtk.Label(label="INSTALL")
        apps_group_lbl.add_css_class("sidebar-group-label")
        apps_group_lbl.set_halign(Gtk.Align.START)
        sidebar.append(apps_group_lbl)

        # "Apps" is a normal page link like the others. Its categories are chips above the
        # app list (built here, placed by the Apps page), so the sidebar is only ever the
        # ten page links and never needs scrolling.
        apps_btn = Gtk.Button(label="📦  Apps")
        apps_btn.add_css_class("sidebar-btn")
        apps_btn.set_halign(Gtk.Align.FILL)
        apps_inner = apps_btn.get_child()
        if isinstance(apps_inner, Gtk.Label):
            apps_inner.set_halign(Gtk.Align.START); apps_inner.set_xalign(0.0)
        apps_btn.connect("clicked", lambda _b: self._switch_tab("main"))
        sidebar.append(apps_btn)
        self._tab_btns["main"] = apps_btn

        # Updating apps belongs with installing them
        update_btn = Gtk.Button(label="🔄  Update Apps")
        update_btn.add_css_class("sidebar-btn")
        update_btn.set_halign(Gtk.Align.FILL)
        update_inner = update_btn.get_child()
        if isinstance(update_inner, Gtk.Label):
            update_inner.set_halign(Gtk.Align.START); update_inner.set_xalign(0.0)
        update_btn.connect("clicked", lambda _b: self._switch_tab("update"))
        sidebar.append(update_btn)
        self._tab_btns["update"] = update_btn

        self._category_chips = Gtk.FlowBox()
        self._category_chips.add_css_class("cat-chip-row")
        self._category_chips.set_selection_mode(Gtk.SelectionMode.NONE)
        self._category_chips.set_homogeneous(False)
        self._category_chips.set_max_children_per_line(14)
        self._category_chips.set_row_spacing(6); self._category_chips.set_column_spacing(6)
        self._category_chips.set_halign(Gtk.Align.FILL)
        self._category_chips.set_hexpand(True)
        self._category_chips.set_valign(Gtk.Align.START)
        self._category_chips.append(self._make_category_btn("all", "All"))
        for cat in APP_CATEGORIES:
            self._category_chips.append(self._make_category_btn(cat["id"], cat["name"]))

        tabs = []
        for group_label, items in groups:
            lbl = Gtk.Label(label=group_label)
            lbl.add_css_class("sidebar-group-label")
            lbl.set_halign(Gtk.Align.START)
            sidebar.append(lbl)
            for page_id, label in items:
                tabs.append((page_id, label))
                btn = Gtk.Button(label=label)
                btn.add_css_class("sidebar-btn")
                btn.set_halign(Gtk.Align.FILL)
                # Gtk.Button(label=...) centers its internal Label by default —
                # pull it left so the icon+text block starts at the button edge.
                inner_lbl = btn.get_child()
                if isinstance(inner_lbl, Gtk.Label):
                    inner_lbl.set_halign(Gtk.Align.START)
                    inner_lbl.set_xalign(0.0)
                btn.connect("clicked", lambda b, pid=page_id: self._switch_tab(pid))
                sidebar.append(btn)
                self._tab_btns[page_id] = btn

        # Spacer + version at bottom
        spacer = Gtk.Box(); spacer.set_vexpand(True)
        sidebar.append(spacer)
        ver_lbl = Gtk.Label(label=f"NEXIS v{NEXIS_APP_VERSION}")
        ver_lbl.add_css_class("nexis-version")
        ver_lbl.set_margin_bottom(10)
        sidebar.append(ver_lbl)

        # Tooltips that also teach the keyboard shortcuts (Ctrl+1 … Ctrl+0)
        for number, page_id in enumerate(self._PAGE_ORDER, start=1):
            button = self._tab_btns.get(page_id)
            if button is not None:
                name = button.get_label().strip().split("  ", 1)[-1]
                button.set_tooltip_text(f"{name}   (Ctrl+{number % 10})")

        self._switch_tab("main")
        self._set_active_category("all")
        return sidebar

    # Order used by the Ctrl+1 … Ctrl+0 shortcuts (same as the sidebar, top to bottom)
    _PAGE_ORDER = ("main", "update", "advanced", "system", "power", "screen",
                   "packages", "history", "diagnostics", "recovery")

    def _make_category_btn(self, cat_id, label):
        btn = Gtk.Button(label=label)
        btn.add_css_class("cat-chip")
        btn.set_tooltip_text("Show only this category" if cat_id != "all" else "Show every app")
        btn.connect("clicked", lambda b, c=cat_id: self._on_category_clicked(c))
        self._cat_btns[cat_id] = btn
        return btn

    def _on_category_clicked(self, cat_id):
        self._switch_tab("main")
        self._set_active_category(cat_id)

    def _set_active_category(self, cat_id):
        self._apps_active_category = cat_id
        for cid, btn in self._cat_btns.items():
            btn.remove_css_class("cat-chip-active")
            if cid == cat_id:
                btn.add_css_class("cat-chip-active")
        if hasattr(self, "_apps_grid"):
            self._apps_grid.invalidate_filter()
            self._update_apps_section_title()

    def _switch_tab(self, page_id):
        for pid, btn in self._tab_btns.items():
            btn.remove_css_class("tab-btn-active")
            btn.remove_css_class("sidebar-btn-active")
        if page_id in self._tab_btns:
            self._tab_btns[page_id].add_css_class("tab-btn-active")
            self._tab_btns[page_id].add_css_class("sidebar-btn-active")
        # Category-button highlighting is controlled independently by
        # _set_active_category — switching tabs doesn't touch it.
        if hasattr(self, "_stack"):
            self._stack.set_visible_child_name(page_id)

    # ─── Global search widget (fixed above sidebar nav) ──────────────────────
    def _build_global_search_widget(self):
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        wrap.add_css_class("global-search-wrap")

        self._gsearch_entry = Gtk.SearchEntry()
        self._gsearch_entry.add_css_class("global-search-entry")
        self._gsearch_entry.set_hexpand(True)
        self._gsearch_entry.set_placeholder_text("Search everything…  (Ctrl+K)")
        # Same fix as the old apps-only search box: don't let SearchEntry
        # swallow every keystroke app-wide (breaks the sudo password field).
        self._gsearch_entry.set_key_capture_widget(None)

        # Popover with results list, anchored to the entry.
        self._gsearch_popover = Gtk.Popover()
        self._gsearch_popover.add_css_class("global-search-popover")
        self._gsearch_popover.set_parent(self._gsearch_entry)
        self._gsearch_popover.set_position(Gtk.PositionType.BOTTOM)
        self._gsearch_popover.set_has_arrow(False)
        self._gsearch_popover.set_autohide(False)  # we control visibility manually

        results_scroll = Gtk.ScrolledWindow()
        results_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        results_scroll.set_min_content_width(260)
        results_scroll.set_max_content_height(360)
        self._gsearch_results_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        results_scroll.set_child(self._gsearch_results_box)
        self._gsearch_popover.set_child(results_scroll)

        self._gsearch_entry.connect("search-changed", self._on_global_search_changed)
        self._gsearch_entry.connect("stop-search", lambda e: self._gsearch_popover.popdown())
        focus_ctl = Gtk.EventControllerFocus()
        focus_ctl.connect("leave", self._on_gsearch_focus_leave)
        self._gsearch_entry.add_controller(focus_ctl)

        wrap.append(self._gsearch_entry)
        return wrap

    def _on_gsearch_focus_leave(self, _ctl):
        # Small delay so a click on a result row still registers before we hide.
        GLib.timeout_add(150, self._maybe_popdown_gsearch)

    def _maybe_popdown_gsearch(self):
        if not self._gsearch_entry.has_focus():
            self._gsearch_popover.popdown()
        return False

    def _on_global_search_changed(self, entry):
        query = entry.get_text()

        child = self._gsearch_results_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self._gsearch_results_box.remove(child)
            child = nxt

        q = query.strip()
        if not q:
            self._gsearch_popover.popdown()
            return

        matches = self._global_search_matches(q)
        if not matches:
            empty = Gtk.Label(label="No results found.")
            empty.add_css_class("gsearch-empty-label")
            empty.set_halign(Gtk.Align.START)
            self._gsearch_results_box.append(empty)
        else:
            for item in matches:
                self._gsearch_results_box.append(self._make_gsearch_result_row(item))

        self._gsearch_popover.popup()

    _CAT_CSS_CLASS = {
        "App": "gsearch-cat-app", "Gaming": "gsearch-cat-gaming",
        "Windows App": "gsearch-cat-windows", "Tool": "gsearch-cat-tool",
        "Driver": "gsearch-cat-driver", "Service": "gsearch-cat-service",
        "Fix": "gsearch-cat-fix", "Section": "gsearch-cat-section",
    }

    def _make_gsearch_result_row(self, item):
        btn = Gtk.Button()
        btn.add_css_class("gsearch-result-row")
        btn.set_has_frame(False)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        icon = Gtk.Label(label=item["icon"])
        icon.add_css_class("gsearch-result-icon")

        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        texts.set_hexpand(True)
        name = Gtk.Label(label=item["name"])
        name.add_css_class("gsearch-result-name")
        name.set_halign(Gtk.Align.START)
        texts.append(name)
        if item["desc"]:
            desc = Gtk.Label(label=item["desc"])
            desc.add_css_class("gsearch-result-meta")
            desc.set_halign(Gtk.Align.START)
            desc.set_wrap(True)
            desc.set_max_width_chars(28)
            texts.append(desc)

        cat = Gtk.Label(label=item["category"])
        cat.add_css_class("gsearch-result-cat")
        cat.add_css_class(self._CAT_CSS_CLASS.get(item["category"], "gsearch-cat-section"))

        row.append(icon); row.append(texts); row.append(cat)
        btn.set_child(row)
        btn.connect("clicked", lambda _b, pid=item["page_id"], cat=item.get("app_category"): self._on_gsearch_result_clicked(pid, cat))
        return btn

    def _on_gsearch_result_clicked(self, page_id, app_category=None):
        self._gsearch_popover.popdown()
        self._gsearch_entry.set_text("")
        self._switch_tab(page_id)
        # Jumping to an app on the Apps page: make sure its category is
        # visible (or "all") so the result the user clicked is actually shown.
        if page_id == "main" and hasattr(self, "_set_active_category"):
            self._set_active_category(app_category or "all")

    # ─── Main page (Apps + Quick Fixes, split) ────────────────────────────────
    def _build_main_page(self):
        # Left side
        left_scroll = Gtk.ScrolledWindow()
        left_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        left_scroll.set_hexpand(True)
        left_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        left_body.set_margin_top(10); left_body.set_margin_bottom(12)
        left_body.set_margin_start(22); left_body.set_margin_end(16)
        left_scroll.set_child(left_body)
        left_body.append(self._build_apps_section())
        return left_scroll

    # ─── Windows Apps page ────────────────────────────────────────────────────
    def _build_windows_page(self):
        left_scroll = Gtk.ScrolledWindow()
        left_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        left_scroll.set_hexpand(True)
        left_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        left_body.set_margin_top(10); left_body.set_margin_bottom(12)
        left_body.set_margin_start(22); left_body.set_margin_end(16)
        left_scroll.set_child(left_body)
        left_body.append(self._build_windows_section())
        return left_scroll

    def _build_windows_section(self):
        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sec.append(self._section_header("COMPATIBILITY", "Windows Apps (Wine / Proton)"))
        notice = Gtk.Label(label="⚠  Wine/Proton run Windows software — performance may vary. AUR required.")
        notice.add_css_class("fix-desc"); notice.set_halign(Gtk.Align.START)
        notice.set_margin_bottom(4)
        sec.append(notice)
        self._win_btns: dict[str, Gtk.Button] = {}
        for app in WINDOWS_APPS:
            sec.append(self._make_windows_card(app))
        return sec

    def _make_windows_card(self, app):
        outer = Gtk.Box(); outer.set_hexpand(True)
        outer.set_margin_top(1); outer.set_margin_bottom(1)
        outer.set_margin_start(1); outer.set_margin_end(1)
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        card.add_css_class("win-app-card"); card.set_hexpand(True)

        icon_lbl = Gtk.Label(label=app["icon"])
        icon_lbl.add_css_class("app-icon-label")
        icon_lbl.set_margin_start(10); icon_lbl.set_margin_top(8); icon_lbl.set_margin_bottom(8)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        info.set_hexpand(True)
        name_lbl = Gtk.Label(label=app["name"])
        name_lbl.add_css_class("app-name"); name_lbl.set_halign(Gtk.Align.START)
        pkgs = " + ".join([app["pkg"]] + app.get("extra_pkgs", []))
        desc_lbl = Gtk.Label(label=f"{app['desc']}  [{pkgs}]")
        desc_lbl.add_css_class("app-pkg"); desc_lbl.set_halign(Gtk.Align.START)
        desc_lbl.set_wrap(True)
        info.append(name_lbl); info.append(desc_lbl)

        btn = Gtk.Button(label="Install")
        btn.add_css_class("btn-win"); btn.set_sensitive(False)
        btn.set_valign(Gtk.Align.CENTER); btn.set_margin_end(10)
        btn.connect("clicked", lambda _, a=app, b=btn: self._on_install_win(a, b))
        self._gate_sudo_button(btn)
        self._win_btns[app["pkg"]] = btn

        card.append(icon_lbl); card.append(info); card.append(btn)
        outer.append(card)
        # Unlock if yay is ready
        GLib.idle_add(lambda b=btn: b.set_sensitive(self.yay_ok and self.sudo_ok) or False)
        return outer

    def _on_install_win(self, app, btn):
        if not self._require_sudo(): return
        if not self.yay_ok:
            self._term_write("Install yay first!\n", "err"); return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        all_pkgs = self._validated_app_package_targets(app)
        if all_pkgs is None:
            self._term_write("Invalid package identifier in this application entry.\n", "err")
            return
        pkgs_str = " ".join(all_pkgs)
        btn.set_label("…"); btn.add_css_class("btn-installing"); btn.set_sensitive(False)
        cmd = self._yay_noninteractive_argv(["-S", "--needed", *all_pkgs])
        self._term_write(f"\n--- Installing {app['name']} ---\n", "info")
        self._term_write(f"$ {shlex.join(cmd)}\n", "cmd_echo")
        self._show_task(f"Installing {app['name']}")

        def done(ok):
            btn.remove_css_class("btn-installing")
            if ok:
                btn.set_label("Installed"); btn.add_css_class("btn-done"); btn.set_sensitive(False)
            else:
                btn.set_label("Retry"); btn.add_css_class("btn-win"); btn.set_sensitive(True)
        self._run_internal_command(cmd, on_done=done)

    # ─── Screen / NVIDIA page ─────────────────────────────────────────────────
    def _build_screen_page(self):
        left_scroll = Gtk.ScrolledWindow()
        left_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        left_scroll.set_hexpand(True)
        left_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        left_body.set_margin_top(10); left_body.set_margin_bottom(12)
        left_body.set_margin_start(22); left_body.set_margin_end(16)
        left_scroll.set_child(left_body)
        left_body.append(self._build_screen_section())
        return left_scroll

    def _build_screen_section(self):
        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sec.append(self._section_header("DISPLAY", "Screen & NVIDIA Issues"))
        grid = Gtk.FlowBox()
        grid.set_max_children_per_line(1); grid.set_min_children_per_line(1)
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_row_spacing(8); grid.set_column_spacing(8)
        for fix in SCREEN_FIXES:
            grid.append(self._make_screen_fix_card(fix))
        sec.append(grid)
        return sec

    def _make_screen_fix_card(self, fix):
        outer = Gtk.Box(); outer.set_hexpand(True)
        outer.set_margin_top(1); outer.set_margin_bottom(1)
        outer.set_margin_start(1); outer.set_margin_end(1)
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        card.add_css_class("screen-fix-card"); card.set_hexpand(True)

        icon_lbl = Gtk.Label(label=fix["icon"])
        icon_lbl.add_css_class("fix-icon")
        icon_lbl.set_margin_start(12); icon_lbl.set_margin_top(12); icon_lbl.set_margin_bottom(12)

        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        text.set_hexpand(True)
        name_lbl = Gtk.Label(label=fix["name"])
        name_lbl.add_css_class("fix-name"); name_lbl.set_halign(Gtk.Align.START)
        desc_lbl = Gtk.Label(label=fix["desc"])
        desc_lbl.add_css_class("fix-desc"); desc_lbl.set_halign(Gtk.Align.START)
        desc_lbl.set_wrap(True)
        text.append(name_lbl); text.append(desc_lbl)

        btn = Gtk.Button(label="Run")
        btn.add_css_class("btn-screen"); btn.set_valign(Gtk.Align.CENTER)
        btn.set_margin_end(12)
        btn.connect("clicked", lambda _, f=fix, b=btn: self._on_screen_fix(f, b))
        self._gate_sudo_button(btn)
        card.append(icon_lbl); card.append(text); card.append(btn)
        outer.append(card)
        return outer

    def _on_screen_fix(self, fix, btn, confirmed=False):
        if not self._require_sudo(): return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        if fix.get("name") == "Clean Cache" and not confirmed:
            self._confirm_managed_action(
                "cache_cleanup",
                [os.path.expanduser("~/.cache/yay"), "/var/cache/pacman/pkg"],
                lambda: self._on_screen_fix(fix, btn, confirmed=True))
            return
        if fix.get("name") == "NVIDIA Secure Boot Warning":
            btn.set_label("…"); btn.set_sensitive(False)
            self._term_write("\n--- Checking Secure Boot status ---\n", "info")

            def secure_boot_done(_ok):
                self._term_write(
                    "If Secure Boot is enabled, unsigned NVIDIA DKMS modules may not load. "
                    "Review firmware settings and distribution signing support.\n", "info")
                btn.set_label("Run"); btn.set_sensitive(True)

            self._run_internal_command(
                ["mokutil", "--sb-state"], on_done=secure_boot_done)
            return
        if fix.get("name") == "Fix Screen Tearing (picom)":
            self._run_picom_fix(btn)
            return
        if fix.get("name") == "Set Max Refresh Rate":
            self._run_max_refresh_rate(btn)
            return
        if fix.get("name") == "Enable NVIDIA DRM Modeset":
            self._run_nvidia_drm_fix(btn)
            return
        self._term_write(
            f"No structured internal operation is registered for screen fix {fix.get('name', 'unknown')}.\n",
            "err")

    def _run_nvidia_drm_fix(self, btn):
        config_path = "/etc/default/grub"
        grub_cfg = "/boot/grub/grub.cfg"
        if not shutil.which("grub-mkconfig") or not shutil.which("cp") or not shutil.which("sed"):
            self._term_write("Required GRUB edit tools are unavailable; no files were changed.\n", "err")
            return
        try:
            info = os.lstat(config_path)
            if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
                raise ValueError("GRUB defaults must be a regular file, not a symlink")
            with open(config_path, encoding="utf-8") as source:
                config_text = source.read()
            settings = re.findall(
                r'^\s*GRUB_CMDLINE_LINUX_DEFAULT="([^"\n]*)"\s*(?:#.*)?$',
                config_text, flags=re.MULTILINE)
            if len(settings) != 1:
                raise ValueError("expected exactly one double-quoted GRUB_CMDLINE_LINUX_DEFAULT setting")
        except (OSError, ValueError) as exc:
            self._term_write(f"Cannot safely update GRUB: {exc}\n", "err")
            return
        if "nvidia_drm.modeset=1" in settings[0].split():
            self._term_write("NVIDIA DRM modeset is already enabled in GRUB.\n", "info")
            return
        import uuid
        backup_path = f"{config_path}.nexis-backup-{uuid.uuid4().hex}"

        def confirmed():
            if self._running:
                self._term_write("[busy] finish current task first.\n", "err")
                return
            btn.set_label("…"); btn.set_sensitive(False)
            self._term_write("\n--- Updating GRUB NVIDIA DRM setting ---\n", "info")
            backup = ["sudo", "-A", "cp", "--no-clobber",
                      "--preserve=mode,ownership,timestamps", "--",
                      config_path, backup_path]
            self._run_internal_command(
                backup, on_done=lambda ok: self._nvidia_grub_backup_done(
                    ok, btn, config_path, grub_cfg, backup_path))

        self._confirm_managed_action(
            "grub_modeset", [config_path, grub_cfg, backup_path], confirmed,
            on_cancel=lambda: self._reset_screen_fix_button(btn))

    def _nvidia_grub_backup_done(self, success, btn, config_path, grub_cfg, backup_path):
        if not success:
            self._reset_screen_fix_button(btn)
            self._term_write("Could not create the GRUB backup; configuration was not edited.\n", "err")
            return
        try:
            backup_info = os.lstat(backup_path)
            if (not stat.S_ISREG(backup_info.st_mode) or stat.S_ISLNK(backup_info.st_mode)
                    or backup_info.st_uid != 0 or backup_info.st_mode & 0o022):
                raise ValueError("backup type, owner, or mode is unsafe")
        except (OSError, ValueError) as exc:
            self._reset_screen_fix_button(btn)
            self._term_write(f"GRUB backup validation failed; configuration was not edited: {exc}\n", "err")
            return
        expression = (
            r'/^[[:space:]]*GRUB_CMDLINE_LINUX_DEFAULT="/ {'
            r' /nvidia_drm\.modeset=1/! s/GRUB_CMDLINE_LINUX_DEFAULT="/'
            r'GRUB_CMDLINE_LINUX_DEFAULT="nvidia_drm.modeset=1 /; }')
        self._run_internal_command(
            ["sudo", "-A", "sed", "-i", expression, config_path],
            on_done=lambda edited: self._nvidia_grub_edit_done(
                edited, btn, config_path, grub_cfg, backup_path))

    def _nvidia_grub_edit_done(self, edited, btn, config_path, grub_cfg, backup_path):
        if not edited:
            self._restore_nvidia_grub_backup(btn, config_path, backup_path, "GRUB edit failed")
            return
        self._run_internal_command(
            ["sudo", "-A", "grub-mkconfig", "-o", grub_cfg],
            on_done=lambda generated: self._nvidia_grub_generation_done(
                generated, btn, config_path, backup_path))

    def _nvidia_grub_generation_done(self, success, btn, config_path, backup_path):
        if success:
            self._term_write(
                f"GRUB config generated. Backup retained at {backup_path}. Reboot to apply.\n",
                "ok")
            self._reset_screen_fix_button(btn)
            return
        self._restore_nvidia_grub_backup(btn, config_path, backup_path, "grub-mkconfig failed")

    def _restore_nvidia_grub_backup(self, btn, config_path, backup_path, reason):
        restore = ["sudo", "-A", "cp", "--preserve=mode,ownership,timestamps",
                   "--", backup_path, config_path]

        def restored(success):
            self._reset_screen_fix_button(btn)
            if success:
                self._term_write(f"{reason}; original GRUB defaults were restored.\n", "err")
            else:
                self._term_write(
                    f"{reason}, and automatic restore failed. Backup remains at {backup_path}.\n",
                    "err")

        self._run_internal_command(restore, on_done=restored)

    @staticmethod
    def _reset_screen_fix_button(btn):
        btn.set_label("Run")
        btn.remove_css_class("btn-installing")
        btn.set_sensitive(True)

    def _run_picom_fix(self, btn):
        btn.set_label("…"); btn.set_sensitive(False)
        self._term_write("\n--- Installing and configuring picom ---\n", "info")
        config_path = os.path.expanduser("~/.config/picom/picom.conf")
        config_text = 'backend = "glx"; vsync = true; glx-no-stencil = true;\n'

        def package_done(success):
            if not success:
                finish(False)
                return
            try:
                import tempfile
                config_dir = os.path.dirname(config_path)
                os.makedirs(config_dir, mode=0o700, exist_ok=True)
                # Never silently destroy an existing picom setup: keep one backup
                # of the original (not overwritten on later runs).
                backup_path = config_path + ".nexis-backup"
                if os.path.isfile(config_path) and not os.path.lexists(backup_path):
                    shutil.copy2(config_path, backup_path)
                    self._term_write(
                        f"Existing picom.conf saved to {backup_path}\n", "info")
                fd, temporary = tempfile.mkstemp(prefix=".picom.conf-", dir=config_dir)
                try:
                    os.fchmod(fd, 0o644)
                    with os.fdopen(fd, "w", encoding="utf-8") as output:
                        output.write(config_text)
                        output.flush()
                        os.fsync(output.fileno())
                    os.replace(temporary, config_path)
                    directory_fd = os.open(
                        config_dir, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                    try:
                        os.fsync(directory_fd)
                    finally:
                        os.close(directory_fd)
                except Exception:
                    try:
                        os.unlink(temporary)
                    except OSError:
                        pass
                    raise
            except OSError as exc:
                self._term_write(f"Could not write picom config: {exc}\n", "err")
                finish(False)
                return

            self._run_internal_command_sequence(
                [["pkill", "picom"], ["picom", "--daemon"]],
                on_done=finish, continue_on_failure_indices={0})

        def finish(success):
            btn.set_label("Run")
            btn.set_sensitive(True)
            if success:
                self._term_write(
                    "picom is running with vsync. Add it to desktop autostart for persistence.\n",
                    "ok")
            else:
                self._term_write("picom setup failed; review the command output.\n", "err")

        self._run_internal_command(
            self._yay_noninteractive_argv(["-S", "--needed", "picom"]),
            on_done=package_done)

    @staticmethod
    def _best_refresh_modes(xrandr_text):
        """Pick, for each connected display, its highest refresh rate *at the
        resolution it is already using* (xrandr marks it with '*'; if nothing is
        marked, its preferred '+' mode, then the first listed one).

        The old logic took the highest rate across every resolution, so a screen
        running 1920x1080 @ 60 Hz could be switched to 1280x720 just because that
        mode offers 144 Hz.
        """
        displays = {}
        current_output = None
        for line in xrandr_text.splitlines():
            match = re.match(r"^(\S+) connected(?:\s|$)", line)
            if match:
                current_output = match.group(1)
                displays[current_output] = []
                continue
            if re.match(r"^\S+ disconnected(?:\s|$)", line):
                current_output = None
                continue
            if current_output is None:
                continue
            mode_match = re.match(r"^\s+(\d+x\d+)\s+(.+)$", line)   # skips interlaced "…i" modes
            if not mode_match:
                continue
            rates, in_use, preferred = [], False, False
            for token in mode_match.group(2).split():
                rate_match = re.fullmatch(r"(\d+(?:\.\d+)?)([*+i]*)", token)
                if rate_match:
                    rates.append(float(rate_match.group(1)))
                    in_use = in_use or "*" in rate_match.group(2)
                    preferred = preferred or "+" in rate_match.group(2)
            if rates:
                displays[current_output].append((mode_match.group(1), max(rates), in_use, preferred))
        best = {}
        for name, modes in displays.items():
            if not modes:
                continue
            chosen = (next((m for m in modes if m[2]), None)
                      or next((m for m in modes if m[3]), None) or modes[0])
            best[name] = (chosen[0], chosen[1])
        return best

    def _run_max_refresh_rate(self, btn):
        operation_id = self._operation_manager.start("display_mode_query", read_only=True)
        if operation_id is None:
            self._term_write("[busy] a conflicting operation is active.\n", "err")
            return
        btn.set_label("…"); btn.set_sensitive(False)
        self._term_write("\n--- Detecting display modes and refresh rates ---\n", "info")
        self._running = True
        self.term_input.set_sensitive(False)

        def query_worker():
            try:
                result = subprocess.run(
                    ["xrandr", "--query"], capture_output=True, text=True,
                    timeout=10, check=False)
                if result.returncode != 0:
                    raise RuntimeError(result.stderr.strip() or
                                       f"xrandr exited with status {result.returncode}")
                best = self._best_refresh_modes(result.stdout)
                commands = [["xrandr", "--output", output_name, "--mode", mode,
                             "--rate", f"{rate:g}"]
                            for output_name, (mode, rate) in best.items()]
                if not commands:
                    raise RuntimeError("xrandr did not report a usable mode for connected displays")
                GLib.idle_add(self._start_max_refresh_commands, commands, btn, operation_id)
            except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as exc:
                GLib.idle_add(self._finish_max_refresh_rate, btn, False, str(exc), operation_id)

        threading.Thread(target=query_worker, daemon=True).start()

    def _start_max_refresh_commands(self, commands, btn, operation_id=None):
        self._operation_manager.finish(operation_id, True)
        self._running = False
        self.term_input.set_sensitive(True)
        self._term_write(
            "Applying highest reported refresh rate for each connected display.\n", "info")
        self._run_internal_command_sequence(
            commands, on_done=lambda ok: self._finish_max_refresh_rate(btn, ok))
        return False

    def _finish_max_refresh_rate(self, btn, success, error="", operation_id=None):
        self._operation_manager.finish(operation_id, success)
        if error:
            self._term_write(f"Could not configure display refresh rate: {error}\n", "err")
        elif success:
            self._term_write("Highest reported refresh modes applied.\n", "ok")
        else:
            self._term_write("A display mode could not be applied.\n", "err")
        btn.set_label("Run"); btn.set_sensitive(True)
        self._running = False
        self.term_input.set_sensitive(True)
        return False

    # ─── Common Issues page ───────────────────────────────────────────────────
    def _build_issues_page(self):
        left_scroll = Gtk.ScrolledWindow()
        left_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        left_scroll.set_hexpand(True)
        left_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        left_body.set_margin_top(10); left_body.set_margin_bottom(12)
        left_body.set_margin_start(22); left_body.set_margin_end(16)
        left_scroll.set_child(left_body)
        left_body.append(self._build_issues_section())
        return left_scroll

    def _build_issues_section(self):
        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sec.append(self._section_header("ONE-CLICK", "Common Issues"))
        grid = Gtk.FlowBox()
        grid.set_max_children_per_line(2); grid.set_min_children_per_line(1)
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_row_spacing(8); grid.set_column_spacing(8)
        grid.set_homogeneous(True)
        for fix in COMMON_FIXES:
            grid.append(self._make_fix_card(fix))
        sec.append(grid)
        return sec

    # ─── Power Management page ────────────────────────────────────────────────
    def _build_power_page(self):
        left_scroll = Gtk.ScrolledWindow()
        left_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        left_scroll.set_hexpand(True)
        left_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        left_body.set_margin_top(10); left_body.set_margin_bottom(12)
        left_body.set_margin_start(22); left_body.set_margin_end(16)
        left_scroll.set_child(left_body)
        left_body.append(self._build_power_section())
        return left_scroll

    def _build_power_section(self):
        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sec.append(self._section_header("LAPTOP", "Power Management"))
        grid = Gtk.FlowBox()
        grid.set_max_children_per_line(2); grid.set_min_children_per_line(1)
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_row_spacing(8); grid.set_column_spacing(8)
        grid.set_homogeneous(True)
        for fix in POWER_FIXES:
            grid.append(self._make_fix_card(fix))
        sec.append(grid)

        sec.append(self._make_sep())
        sec.append(self._build_sleep_section())
        return sec

    def _build_sleep_section(self):
        sub = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sub.append(self._section_header("IDLE", "Sleep / Screen Timeout"))

        # Sleep timeout row
        sleep_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        sleep_row.add_css_class("fix-card"); sleep_row.set_hexpand(True)
        sleep_row.set_margin_top(2); sleep_row.set_margin_bottom(2)

        icon = Gtk.Label(label="😴"); icon.add_css_class("fix-icon")
        icon.set_margin_start(12); icon.set_margin_top(12); icon.set_margin_bottom(12)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); info.set_hexpand(True)
        Gtk.Label(label="Sleep Timeout")  # placeholder
        name_lbl = Gtk.Label(label="Sleep Timeout")
        name_lbl.add_css_class("fix-name"); name_lbl.set_halign(Gtk.Align.START)
        desc_lbl = Gtk.Label(label="Minutes until system sleeps (0 = never)")
        desc_lbl.add_css_class("fix-desc"); desc_lbl.set_halign(Gtk.Align.START)
        info.append(name_lbl); info.append(desc_lbl)

        self._sleep_spin = Gtk.SpinButton.new_with_range(0, 120, 5)
        self._sleep_spin.set_value(20); self._sleep_spin.set_valign(Gtk.Align.CENTER)
        self._sleep_spin.set_margin_end(8)

        sleep_btn = Gtk.Button(label="Apply")
        sleep_btn.add_css_class("btn-fix"); sleep_btn.set_valign(Gtk.Align.CENTER)
        sleep_btn.set_margin_end(12)
        sleep_btn.connect("clicked", self._on_apply_sleep)
        self._gate_sudo_button(sleep_btn)

        sleep_row.append(icon); sleep_row.append(info)
        sleep_row.append(self._sleep_spin); sleep_row.append(sleep_btn)
        sub.append(sleep_row)
        return sub

    def _on_apply_sleep(self, btn):
        if not self._require_sudo(): return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        val = int(self._sleep_spin.get_value())
        secs = val * 60 if val > 0 else 0
        btn.set_label("…"); btn.set_sensitive(False)
        self._term_write(f"\n--- Setting sleep timeout to {val} min ---\n", "info")

        def done(ok):
            btn.set_label("Apply"); btn.set_sensitive(True)
            if ok:
                self._term_write(f"Sleep timeout set to {val} min.\n", "ok")
            else:
                self._term_write(
                    "Could not set the sleep timeout with gsettings or xset.\n", "err")
        self._run_internal_command_fallback([
            ["gsettings", "set", "org.gnome.settings-daemon.plugins.power",
             "sleep-inactive-ac-timeout", str(secs)],
            ["xset", "s", str(secs)],
        ], on_done=done)

    # ─── Package Backup / Restore page ───────────────────────────────────────
    def _build_packages_page(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.set_vexpand(True)

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        toolbar.set_margin_top(18); toolbar.set_margin_bottom(10)
        toolbar.set_margin_start(22); toolbar.set_margin_end(22)
        title = Gtk.Label(label="Package Backup & Restore")
        title.add_css_class("section-title"); title.set_hexpand(True)
        title.set_halign(Gtk.Align.START)
        toolbar.append(title)
        outer.append(toolbar)

        sep = Gtk.Separator(); sep.add_css_class("dim-sep"); outer.append(sep)

        scroll = Gtk.ScrolledWindow(); scroll.set_vexpand(True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        body.set_margin_top(20); body.set_margin_bottom(24)
        body.set_margin_start(22); body.set_margin_end(22)
        scroll.set_child(body)

        # ── Pacman backup ──
        body.append(self._section_header("OFFICIAL", "Pacman Package List"))
        body.append(self._make_pkg_card(
            icon="💾", title="Save Pacman List",
            desc=f"Saves explicitly installed packages → {PKG_BACKUP_DEST}",
            btn_label="Save",
            cmd={"kind": "save", "manager": "pacman", "path": PKG_BACKUP_DEST},
            copy_path=PKG_BACKUP_DEST,
        ))
        body.append(self._make_pkg_card(
            icon="📥", title="Restore Pacman List",
            desc=f"Installs packages from {PKG_BACKUP_DEST}",
            btn_label="Restore",
            cmd={"kind": "restore", "manager": "pacman", "path": PKG_BACKUP_DEST},
        ))

        body.append(self._make_sep())

        # ── AUR backup ──
        body.append(self._section_header("AUR", "AUR Package List"))
        body.append(self._make_pkg_card(
            icon="💾", title="Save AUR List",
            desc=f"Saves AUR-installed packages → {AUR_BACKUP_DEST}",
            btn_label="Save",
            cmd={"kind": "save", "manager": "yay", "path": AUR_BACKUP_DEST},
            copy_path=AUR_BACKUP_DEST,
        ))
        body.append(self._make_pkg_card(
            icon="📥", title="Restore AUR List",
            desc=f"Re-installs AUR packages from {AUR_BACKUP_DEST}",
            btn_label="Restore",
            cmd={"kind": "restore", "manager": "yay", "path": AUR_BACKUP_DEST},
        ))

        outer.append(scroll)
        return outer

    def _make_pkg_card(self, icon, title, desc, btn_label, cmd, copy_path=None):
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        card.add_css_class("pkg-backup-card"); card.set_hexpand(True)

        icon_lbl = Gtk.Label(label=icon); icon_lbl.add_css_class("fix-icon")
        icon_lbl.set_margin_start(4); icon_lbl.set_margin_top(4); icon_lbl.set_margin_bottom(4)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); info.set_hexpand(True)
        name_lbl = Gtk.Label(label=title); name_lbl.add_css_class("fix-name"); name_lbl.set_halign(Gtk.Align.START)
        desc_lbl = Gtk.Label(label=desc); desc_lbl.add_css_class("fix-desc"); desc_lbl.set_halign(Gtk.Align.START)
        desc_lbl.set_wrap(True)
        info.append(name_lbl); info.append(desc_lbl)

        btn = Gtk.Button(label=btn_label); btn.add_css_class("btn-fix")
        btn.set_valign(Gtk.Align.CENTER)
        btn.connect("clicked", lambda _, c=cmd, b=btn: self._on_pkg_action(c, b))
        if cmd.get("kind") == "restore" or copy_path:
            self._gate_sudo_button(btn)

        card.append(icon_lbl); card.append(info); card.append(btn)

        if copy_path:
            copy_btn = Gtk.Button(label="📋 Copy")
            copy_btn.add_css_class("batch-btn"); copy_btn.set_valign(Gtk.Align.CENTER)
            copy_btn.set_margin_end(4)
            copy_btn.connect("clicked", lambda _, p=copy_path: self._copy_file_to_clipboard(p))
            self._gate_sudo_button(copy_btn)
            card.append(copy_btn)

        return card

    def _on_pkg_action(self, cmd, btn):
        if (not isinstance(cmd, dict)
                or cmd.get("kind") not in ("save", "restore")
                or cmd.get("manager") not in ("pacman", "yay")
                or not isinstance(cmd.get("path"), str)):
            self._term_write("Invalid package backup action.\n", "err")
            return
        if cmd["kind"] == "restore" and not self._require_sudo():
            return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        btn.set_label("…"); btn.set_sensitive(False)
        self._switch_tab("main")

        def done(ok):
            btn.set_label("Done ✓" if ok else "Retry")
            btn.set_sensitive(True)

        if cmd["kind"] == "save":
            self._save_package_list(cmd["manager"], cmd["path"], done)
            return

        try:
            with open(cmd["path"], encoding="utf-8") as package_file:
                packages = package_file.read().split()
        except OSError as exc:
            self._term_write(f"Could not read package list {cmd['path']}: {exc}\n", "err")
            btn.set_label("Retry"); btn.set_sensitive(True)
            return
        if not packages:
            self._term_write("Package list is empty; nothing to restore.\n", "err")
            btn.set_label("Retry"); btn.set_sensitive(True)
            return
        packages = self._validated_package_targets(packages)
        if packages is None:
            self._term_write("Package list contains an invalid target; nothing was installed.\n", "err")
            btn.set_label("Retry"); btn.set_sensitive(True)
            return
        if cmd["manager"] == "pacman":
            argv = ["sudo", "-A", "pacman", "-S", "--needed", "--noconfirm",
                    "--", *packages]
        else:
            argv = self._yay_noninteractive_argv(["-S", "--needed", *packages])
        self._term_write(f"$ {shlex.join(argv)}\n", "cmd_echo")
        self._run_internal_command(argv, on_done=done)

    def _save_package_list(self, manager, path, on_done):
        """Query and atomically save an explicit package list without a shell."""
        if manager not in ("pacman", "yay") or not isinstance(path, str):
            self._term_write("Invalid package list save request.\n", "err")
            on_done(False)
            return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err")
            on_done(False)
            return
        operation_id = self._operation_manager.start("package_list_backup")
        if operation_id is None:
            self._term_write("[busy] a conflicting operation is active.\n", "err")
            on_done(False)
            return
        self._running = True
        self.term_input.set_sensitive(False)
        command = [manager, "-Qqe"]
        history = shlex.join(command) + " > " + path
        self._term_write(f"$ {shlex.join(command)}  (save to {path})\n", "cmd_echo")

        def worker():
            success = False
            error = ""
            temporary = None
            try:
                result = subprocess.run(command, capture_output=True, text=True, timeout=30)
                if result.returncode != 0:
                    raise RuntimeError(result.stderr.strip() or
                                       f"{manager} exited with status {result.returncode}")
                packages = result.stdout.splitlines()
                if any(not re.fullmatch(r"[A-Za-z0-9@._+:-]+", package)
                       for package in packages):
                    raise ValueError("package query returned an invalid identifier")
                directory = os.path.dirname(os.path.abspath(path))
                import tempfile
                fd, temporary = tempfile.mkstemp(prefix=".nexis-package-list-", dir=directory)
                with os.fdopen(fd, "w", encoding="utf-8") as output:
                    output.write("".join(package + "\n" for package in packages))
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(temporary, path)
                temporary = None
                try:
                    directory_fd = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                    try:
                        os.fsync(directory_fd)
                    finally:
                        os.close(directory_fd)
                except OSError:
                    pass
                success = True
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                error = str(exc)
            finally:
                if temporary:
                    try:
                        os.unlink(temporary)
                    except OSError:
                        pass
                if error:
                    GLib.idle_add(self._term_write, f"Could not save package list: {error}\n", "err")
                GLib.idle_add(self._cmd_finished, success, on_done, history, operation_id)

        self._start_tracked_worker(worker, name="nexis-package-list-backup")

    def _copy_file_to_clipboard(self, path):
        try:
            with open(path) as f:
                content = f.read()
            clipboard = Gdk.Display.get_default().get_clipboard()
            clipboard.set(content)
            self._term_write(f"Copied {path} to clipboard.\n", "ok")
        except Exception as exc:
            self._term_write(f"Could not copy: {exc}\n", "err")

    # ─── Gaming page ──────────────────────────────────────────────────────────
    def _build_gaming_page(self):
        left_scroll = Gtk.ScrolledWindow()
        left_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        left_scroll.set_hexpand(True)
        left_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        left_body.set_margin_top(10); left_body.set_margin_bottom(12)
        left_body.set_margin_start(22); left_body.set_margin_end(16)
        left_scroll.set_child(left_body)
        left_body.append(self._build_gaming_section())
        return left_scroll

    # ─── System page (Drivers + Performance) ─────────────────────────────────
    def _build_system_page(self):
        left_scroll = Gtk.ScrolledWindow()
        left_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        left_scroll.set_hexpand(True)
        left_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        left_body.set_margin_top(10); left_body.set_margin_bottom(12)
        left_body.set_margin_start(22); left_body.set_margin_end(16)
        left_scroll.set_child(left_body)
        left_body.append(self._build_drivers_section())
        left_body.append(self._make_sep())
        left_body.append(self._build_performance_section())
        left_body.append(self._make_sep())
        left_body.append(self._build_tools_section())
        left_body.append(self._make_sep())
        left_body.append(self._build_services_section())
        return left_scroll

    # ─── Advanced fixes page ──────────────────────────────────────────────────
    def _build_advanced_page(self):
        # Full-width scroll — no paned split needed here
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_hexpand(True)
        scroll.set_vexpand(True)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        body.set_margin_top(10); body.set_margin_bottom(12)
        body.set_margin_start(22); body.set_margin_end(22)
        scroll.set_child(body)
        body.append(self._build_advanced_fixes_section())
        return scroll
    def _section_header(self, eyebrow, title, action=None):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        labels.set_hexpand(True)
        ey = Gtk.Label(label=eyebrow); ey.add_css_class("section-eyebrow"); ey.set_halign(Gtk.Align.START)
        ti = Gtk.Label(label=title);   ti.add_css_class("section-title");   ti.set_halign(Gtk.Align.START)
        labels.append(ey); labels.append(ti)
        row.append(labels)
        if action:
            row.append(action)
        return row

    def _make_sep(self):
        s = Gtk.Separator(); s.add_css_class("dim-sep"); return s

    # ─── Apps section ─────────────────────────────────────────────────────────
    def _build_apps_section(self):
        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        header = self._section_header("PACKAGES", "Install Apps")
        self._apps_section_header = header
        # Drill into the header to grab the title Gtk.Label so we can update
        # it live when the selected category changes (labels box -> title).
        self._apps_section_title_lbl = None
        labels_box = header.get_first_child()
        if labels_box is not None:
            child = labels_box.get_first_child()
            while child is not None:
                if "section-title" in (child.get_css_classes() or []):
                    self._apps_section_title_lbl = child
                    break
                child = child.get_next_sibling()
        sec.append(header)

        # ── Search bar ────────────────────────────────────────────────────────
        search_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        search_row.set_margin_bottom(4)
        self._search_entry = Gtk.SearchEntry()
        self._search_entry.add_css_class("search-entry")
        self._search_entry.set_hexpand(True)
        self._search_entry.set_placeholder_text("Search apps…")
        # Disable GTK4's default key-capture behaviour — without this,
        # SearchEntry intercepts ALL keystrokes window-wide, which means
        # typing in the sudo password entry only registers the first character.
        self._search_entry.set_key_capture_widget(None)
        self._search_entry.connect("search-changed", self._on_search_changed)
        clear_btn = Gtk.Button(label="✕")
        clear_btn.add_css_class("search-clear-btn")
        clear_btn.connect("clicked", self._on_search_clear)
        search_row.append(self._search_entry)
        search_row.append(clear_btn)
        sec.append(search_row)
        sec.append(self._category_chips)        # category filter chips (built with the sidebar)

        # ── App grid ──────────────────────────────────────────────────────────
        self._apps_grid = Gtk.FlowBox()
        # One fixed column. With "up to 2 per line" GTK picked 2 columns on the
        # first layout pass (before real widths are known) and then reflowed to
        # 1 wider column, which showed as a visible jump right after launch.
        self._apps_grid.set_max_children_per_line(1); self._apps_grid.set_min_children_per_line(1)
        self._apps_grid.set_selection_mode(Gtk.SelectionMode.NONE)
        self._apps_grid.set_row_spacing(8); self._apps_grid.set_column_spacing(8)
        self._apps_grid.set_homogeneous(True)
        self._apps_grid.set_filter_func(self._app_filter_func)

        self._app_card_widgets = []
        # APPS + GAMING_APPS + WINDOWS_APPS are all merged into one grid so
        # every app — including Gaming and Windows Apps — shows up together
        # under Apps ▸ All, and can be narrowed down via Apps ▸ Gaming /
        # Apps ▸ Windows Apps like any other category.
        for app in APPS + GAMING_APPS + WINDOWS_APPS:
            outer = self._make_app_card(app)
            self._apps_grid.append(outer)
            self._app_card_widgets.append((outer, app))

        # Empty state label
        self._search_empty = Gtk.Label(label="No apps match your search.")
        self._search_empty.add_css_class("search-empty-label")
        self._search_empty.set_halign(Gtk.Align.CENTER)
        self._search_empty.set_margin_top(20)
        self._search_empty.set_visible(False)

        sec.append(self._apps_grid)
        sec.append(self._search_empty)
        return sec

    # ─── App icon loading ─────────────────────────────────────────────────────
    def _make_app_icon_widget(self, app):
        """Return an app logo slot with a text monogram fallback."""
        pkg = app["pkg"]
        stack = Gtk.Stack()
        stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        stack.set_transition_duration(200)
        stack.set_margin_start(6); stack.set_margin_top(4); stack.set_margin_bottom(4)

        # Use a text monogram when no downloaded logo is available.
        lbl = Gtk.Label(label=(app.get("name") or pkg).strip()[:1].upper())
        lbl.add_css_class("app-icon-label")
        lbl.set_size_request(44, 44)
        stack.add_named(lbl, "monogram")

        # Image slot (empty placeholder)
        img = Gtk.Image()
        img.set_pixel_size(40)
        img.set_size_request(44, 44)
        stack.add_named(img, "image")

        stack.set_visible_child_name("monogram")

        # Check if already cached AND valid (> 1KB)
        cached = self._icon_cache_path(pkg)
        if cached and os.path.exists(cached) and os.path.getsize(cached) > 1024:
            img.set_from_file(cached)
            stack.set_visible_child_name("image")
        else:
            # store reference for swap after download
            with self._icon_placeholders_lock:
                self._icon_placeholders[pkg] = (stack, img)

        return stack

    def _icon_cache_path(self, pkg):
        if pkg not in APP_ICON_URLS:
            return None
        # Always save as .png regardless of source URL extension
        return os.path.join(ICON_CACHE_DIR, f"{pkg}.png")

    def _preload_icons(self):
        """Download missing or corrupt icons in background threads."""
        os.makedirs(ICON_CACHE_DIR, exist_ok=True)
        for pkg in APP_ICON_URLS:
            path = self._icon_cache_path(pkg)
            if not path:
                continue
            needs_download = (
                not os.path.exists(path) or
                os.path.getsize(path) < 1024
            )
            if needs_download:
                if os.path.exists(path):
                    os.remove(path)
                threading.Thread(
                    target=self._download_icon, args=(pkg, path),
                    daemon=True).start()
        return False  # one-shot GLib.idle_add

    def _download_icon(self, pkg, path):
        """Download icon with multiple URL fallbacks. Skips SVG files."""
        url = APP_ICON_URLS.get(pkg)
        if not url:
            return

        # Fallback chain per package — tries primary URL first, then fallbacks
        FALLBACKS = {
            "discord":    [
                "https://w7.pngwing.com/pngs/1023/637/png-transparent-discord-hd-logo.png",
                "https://discord.com/assets/f9bb9c4af2b9c32a2c5ee0014661546d.png",
            ],
            "steam":      [
                "https://w7.pngwing.com/pngs/186/621/png-transparent-steam-logo-illustration-playerunknown-s-battlegrounds-steam-logo-video-game-computer-icons-steam-logo-icon-miscellaneous-scalable-vector-graphics-steam-machine.png",
                "https://store.steampowered.com/favicon.ico",
            ],
            "brave-bin":  [
                "https://w7.pngwing.com/pngs/727/501/png-transparent-brave-browser.png",
            ],
            "vlc":        [
                "https://w7.pngwing.com/pngs/139/153/png-transparent-vlc-media-player-computer-icons-others-orange-media-media-player.png",
            ],
            "spotify":    [
                "https://w7.pngwing.com/pngs/420/432/png-transparent-spotify-logo-spotify-computer-icons-podcast-music-apps-miscellaneous-angle-logo.png",
            ],
            "visual-studio-code-bin": [
                "https://w7.pngwing.com/pngs/512/824/png-transparent-visual-studio-code-hd-logo.png",
            ],
            "firefox":    [
                "https://w7.pngwing.com/pngs/865/622/png-transparent-firefox-mozilla-foundation-web-browser-add-on-firefox-orange-logo-computer-wallpaper.png",
            ],
            "obsidian":   [
                "https://w7.pngwing.com/pngs/428/777/png-transparent-obsidian-macos-bigsur-icon.png",
            ],
            "openrgb":    [
                "https://user-images.githubusercontent.com/10430358/116797687-45a59900-aa9d-11eb-8a67-d7199b799693.png",
                "https://gitlab.com/CalcProgrammer1/OpenRGB/-/raw/master/qt/resources/icons/openrgb.png",
            ],
            "easyeffects":[
                "https://dl.flathub.org/media/com/github/wwmm/easyeffects/128x128/icon.png",
            ],
            "lutris":     [
                "https://linux-gaming.kwindu.eu/images/5/51/Lutris_icon.png",
                "https://raw.githubusercontent.com/lutris/lutris/master/share/icons/hicolor/256x256/apps/lutris.png",
            ],
            "heroic-games-launcher-bin": [
                "https://img.utdstc.com/icon/fe3/a54/fe3a54052989252ccc96b66b1633c286209a169c57f9e24275bf109179440991:600",
                "https://raw.githubusercontent.com/Heroic-Games-Launcher/HeroicGamesLauncher/main/public/heroic_icon.png",
            ],
            "protonup-qt":[
                "https://dl.flathub.org/media/net/davidotek/pupgui2/128x128/icon.png",
                "https://raw.githubusercontent.com/DavidoTek/ProtonUp-Qt/main/img/app.png",
            ],
            "mangohud":   [
                "https://raw.githubusercontent.com/flightlessmango/MangoHud/master/assets/mangohud_icon_256.png",
            ],
            "gamemode":   [
                "https://dl.flathub.org/media/io/github/FeralInteractive/gamemode/128x128/icon.png",
            ],
            "timeshift":  [
                "https://raw.githubusercontent.com/linuxmint/timeshift/master/share/icons/hicolor/256x256/apps/timeshift.png",
            ],
            "gparted":    [
                "https://dl.flathub.org/media/org/gnome/GParted/128x128/icon.png",
            ],
            "hardinfo2":  [
                "https://raw.githubusercontent.com/hardinfo2/hardinfo2/main/data/pixmaps/hardinfo2.png",
            ],
            "stacer":     [
                "https://dl.flathub.org/media/com/oguzhaninan/Stacer/128x128/icon.png",
                "https://raw.githubusercontent.com/oguzhaninan/Stacer/master/AppImage/stacer.png",
            ],
            "flatpak":    [
                "https://dl.flathub.org/media/io/github/flatpak/flatpak/128x128/icon.png",
            ],
            "wine":       [
                "https://raw.githubusercontent.com/nicehash/NiceHashQuickMiner/master/icons/steam.png",
            ],
            "neofetch":   [],
        }

        headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) NEXIS/9.5",
            "Accept": "image/png,image/jpeg,image/*",
        }

        urls_to_try = FALLBACKS.get(pkg, [url])
        if url not in urls_to_try:
            urls_to_try = [url] + urls_to_try

        for try_url in urls_to_try:
            # Skip SVG URLs entirely — GTK4 can't load SVG from file path
            if try_url.endswith(".svg") or ".svg?" in try_url:
                continue
            try:
                req = urllib.request.Request(try_url, headers=headers)
                with urllib.request.urlopen(req, timeout=10) as r:
                    ctype = r.headers.get("Content-Type", "")
                    # Skip SVG content
                    if "svg" in ctype:
                        continue
                    data = r.read()
                # Must be at least 1KB and start with PNG/JPEG magic bytes
                if len(data) < 1024:
                    continue
                is_png  = data[:4] == b'\x89PNG'
                is_jpg  = data[:2] == b'\xff\xd8'
                is_webp = data[:4] == b'RIFF' and data[8:12] == b'WEBP'
                if not (is_png or is_jpg or is_webp):
                    continue
                with open(path, "wb") as f:
                    f.write(data)
                GLib.idle_add(self._swap_icon_widget, pkg, path)
                return  # success
            except Exception:
                continue  # try next URL

        # No callback is queued on total failure, so discard the placeholder
        # here rather than retaining a detached widget indefinitely.
        GLib.idle_add(self._discard_icon_placeholder, pkg)

    def _discard_icon_placeholder(self, pkg):
        with self._icon_placeholders_lock:
            self._icon_placeholders.pop(pkg, None)
        return GLib.SOURCE_REMOVE

    def _swap_icon_widget(self, pkg, path):
        """Switch Stack from emoji to image after download completes."""
        with self._icon_placeholders_lock:
            entry = self._icon_placeholders.pop(pkg, None)
        if not entry: return
        stack, img = entry
        try:
            img.set_from_file(path)
            stack.set_visible_child_name("image")
        except Exception:
            pass  # keep emoji on any error

    def _make_app_card(self, app):
        outer = Gtk.Box()
        outer.set_hexpand(True)
        outer.set_margin_top(1); outer.set_margin_bottom(1)
        outer.set_margin_start(1); outer.set_margin_end(1)
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        card.add_css_class("app-card"); card.set_hexpand(True)

        # Icon: try cached image first, fallback to emoji label
        pkg = app["pkg"]
        icon_widget = self._make_app_icon_widget(app)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        info.set_hexpand(True)
        name_lbl = Gtk.Label(label=app["name"])
        name_lbl.add_css_class("app-name"); name_lbl.set_halign(Gtk.Align.START)
        pkg_lbl = Gtk.Label(label=app["pkg"])
        pkg_lbl.add_css_class("app-pkg"); pkg_lbl.set_halign(Gtk.Align.START)
        info.append(name_lbl); info.append(pkg_lbl)
        if app.get("desc"):
            desc_lbl = Gtk.Label(label=app["desc"])
            desc_lbl.add_css_class("app-desc"); desc_lbl.set_halign(Gtk.Align.START)
            desc_lbl.set_wrap(True); desc_lbl.set_max_width_chars(36)
            info.append(desc_lbl)

        btn = Gtk.Button(label="Install")
        btn.add_css_class("btn-install"); btn.set_sensitive(False)
        btn.set_valign(Gtk.Align.CENTER); btn.set_margin_end(4)
        btn.connect("clicked", lambda _, a=app, b=btn: self._on_install_with_history(a, b))
        self._app_btns[app["pkg"]] = btn

        reinstall_btn = Gtk.Button(label="↻")
        reinstall_btn.add_css_class("btn-reinstall")
        reinstall_btn.set_valign(Gtk.Align.CENTER); reinstall_btn.set_margin_end(4)
        reinstall_btn.set_tooltip_text("Reinstall")
        reinstall_btn.set_visible(False)
        reinstall_btn.connect("clicked", lambda _, a=app, b=btn: self._on_install_with_history(a, b, reinstall=True))
        self._app_reinstall_btns[app["pkg"]] = reinstall_btn

        uninstall_btn = Gtk.Button(label="🗑")
        uninstall_btn.add_css_class("btn-uninstall")
        uninstall_btn.set_valign(Gtk.Align.CENTER); uninstall_btn.set_margin_end(10)
        uninstall_btn.set_tooltip_text("Uninstall")
        uninstall_btn.set_visible(False)
        uninstall_btn.connect("clicked", lambda _, a=app, b=btn: self._on_uninstall_clicked(a, b))
        self._app_uninstall_btns[app["pkg"]] = uninstall_btn

        card.append(icon_widget); card.append(info); card.append(btn); card.append(reinstall_btn); card.append(uninstall_btn)
        outer.append(card)
        return outer

    # ─── Gaming section ───────────────────────────────────────────────────────
    # ─── Search + category filtering ───────────────────────────────────────────
    def _on_search_changed(self, entry):
        self._search_query = entry.get_text().strip().lower()
        self._apps_grid.invalidate_filter()
        # Show/hide empty state
        visible_count = sum(
            1 for _, app in self._app_card_widgets
            if self._app_visible(app)
        )
        self._search_empty.set_visible(visible_count == 0)
        self._update_apps_section_title()

    def _on_search_clear(self, _):
        self._search_entry.set_text("")
        self._search_query = ""
        self._apps_grid.invalidate_filter()
        self._search_empty.set_visible(False)
        self._update_apps_section_title()

    def _matches_search(self, app: dict) -> bool:
        if not self._search_query:
            return True
        q = self._search_query
        return (q in app["name"].lower() or
                q in app["pkg"].lower() or
                q in app.get("desc", "").lower())

    def _matches_category(self, app: dict) -> bool:
        cat = getattr(self, "_apps_active_category", "all")
        if cat == "all":
            return True
        return app.get("category") == cat

    def _app_visible(self, app: dict) -> bool:
        return self._matches_category(app) and self._matches_search(app)

    def _update_apps_section_title(self):
        if not getattr(self, "_apps_section_title_lbl", None):
            return
        cat = getattr(self, "_apps_active_category", "all")
        if cat == "all":
            title = "Install Apps"
        else:
            title = f'{APP_CATEGORY_NAMES.get(cat, cat.title())} Apps'
        self._apps_section_title_lbl.set_label(title)

    def _app_filter_func(self, child) -> bool:
        # FlowBox filter: match child widget to app dict
        widget = child.get_child()
        for outer, app in self._app_card_widgets:
            if outer is widget:
                return self._app_visible(app)
        return True

    def _build_gaming_section(self):
        batch_btn = Gtk.Button(label="Install All")
        batch_btn.add_css_class("batch-btn")
        batch_btn.set_sensitive(False)
        batch_btn.connect("clicked", lambda _: self._batch_install(GAMING_APPS))
        self._gaming_batch_btn = batch_btn

        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sec.append(self._section_header("GAMING", "Game Launchers & Tools", batch_btn))

        grid = Gtk.FlowBox()
        grid.set_max_children_per_line(2); grid.set_min_children_per_line(1)
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_row_spacing(8); grid.set_column_spacing(8)
        grid.set_homogeneous(True)
        for app in GAMING_APPS:
            grid.append(self._make_app_card(app))
        sec.append(grid)
        return sec

    # ─── Useful tools section ─────────────────────────────────────────────────
    def _build_tools_section(self):
        batch_btn = Gtk.Button(label="Install All")
        batch_btn.add_css_class("batch-btn")
        batch_btn.set_sensitive(False)
        batch_btn.connect("clicked", lambda _: self._batch_install(TOOLS))
        self._tools_batch_btn = batch_btn

        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sec.append(self._section_header("BEGINNER", "Useful Tools", batch_btn))

        grid = Gtk.FlowBox()
        grid.set_max_children_per_line(2); grid.set_min_children_per_line(1)
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_row_spacing(8); grid.set_column_spacing(8)
        grid.set_homogeneous(True)
        for tool in TOOLS:
            grid.append(self._make_app_card(tool))
        sec.append(grid)
        return sec

    # ─── Quick fixes section ──────────────────────────────────────────────────
    def _build_fixes_section(self):
        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sec.append(self._section_header("QUICK FIXES", "Common System Fixes"))
        grid = Gtk.FlowBox()
        grid.set_max_children_per_line(2); grid.set_min_children_per_line(1)
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_row_spacing(8); grid.set_column_spacing(8)
        grid.set_homogeneous(True)
        for fix in FIXES:
            grid.append(self._make_fix_card(fix))
        sec.append(grid)
        return sec

    def _make_fix_card(self, fix):
        outer = Gtk.Box(); outer.set_hexpand(True)
        outer.set_margin_top(1); outer.set_margin_bottom(1)
        outer.set_margin_start(1); outer.set_margin_end(1)
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        card.add_css_class("fix-card"); card.set_hexpand(True)

        icon_lbl = Gtk.Label(label=fix["icon"])
        icon_lbl.add_css_class("fix-icon")
        icon_lbl.set_margin_start(12); icon_lbl.set_margin_top(12); icon_lbl.set_margin_bottom(12)

        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        text.set_hexpand(True)
        name_lbl = Gtk.Label(label=fix["name"])
        name_lbl.add_css_class("fix-name"); name_lbl.set_halign(Gtk.Align.START)
        desc_lbl = Gtk.Label(label=fix["desc"])
        desc_lbl.add_css_class("fix-desc"); desc_lbl.set_halign(Gtk.Align.START)
        text.append(name_lbl); text.append(desc_lbl)

        btn = Gtk.Button(label="Run")
        btn.add_css_class("btn-fix"); btn.set_valign(Gtk.Align.CENTER)
        btn.set_margin_end(12)
        critical_names = {"Full System Update", "Fix: Boot Issues"}
        handler = self._on_fix_critical if fix.get("name") in critical_names else self._on_fix
        btn.connect("clicked", lambda _, f=fix, b=btn, h=handler: h(f, b))
        self._gate_sudo_button(btn)
        card.append(icon_lbl); card.append(text); card.append(btn)
        outer.append(card)
        return outer

    # ─── Advanced fixes section (WiFi / BT full diagnostic) ──────────────────
    def _build_advanced_fixes_section(self):
        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        sec.append(self._section_header("ADVANCED SYSTEM FIXING", "Advanced System Fixing"))

        # ── Group labels ──────────────────────────────────────────────────────
        groups = [
            ("📡  Networking", [
                ALL_FIXES["bluetooth"],
                ALL_FIXES["wifi"],
            ]),
            ("🔊  Sound", [
                ALL_FIXES["no_sound"],
                ALL_FIXES["sound_stuttering"],
            ]),
            ("🖥️  System", [
                ALL_FIXES["boot_issues"],
                ALL_FIXES["wrong_clock"],
                ALL_FIXES["printer"],
            ]),
            ("🧹  Maintenance", [
                ALL_FIXES["clean_cache"],
                ALL_FIXES["full_update"],
                ALL_FIXES["advanced_cleanup"],
            ]),
            ("🔋  Power", [
                ALL_FIXES["tlp"],
                ALL_FIXES["auto_cpufreq"],
            ]),
            ("🔬  Diagnostics", None),   # advanced step-chain cards below
        ]

        for group_name, fixes in groups:
            # Group eyebrow label
            grp_lbl = Gtk.Label(label=group_name)
            grp_lbl.add_css_class("section-eyebrow")
            grp_lbl.set_halign(Gtk.Align.START)
            grp_lbl.set_margin_top(8)
            sec.append(grp_lbl)

            if fixes is None:
                # Diagnostics: advanced step-chain cards
                wifi_card = self._make_advanced_fix_card(
                    icon="📡",
                    title="Full Wi-Fi Diagnostic & Fix",
                    desc="Checks hardware, restarts NetworkManager, unblocks rfkill, scans networks.",
                    btn_label="Run Wi-Fi Fix",
                    steps=WIFI_FIX_STEPS,
                )
                sec.append(wifi_card)
                bt_card = self._make_advanced_fix_card(
                    icon="🔵",
                    title="Full Bluetooth Diagnostic & Fix",
                    desc="Checks hardware, reloads kernel modules, unblocks rfkill, restarts service.",
                    btn_label="Run BT Fix",
                    steps=BT_FIX_STEPS,
                )
                sec.append(bt_card)
                sfi_card = self._make_sfi_scan_card()
                sec.append(sfi_card)
                continue

            # Regular fix cards in a 2-column grid
            grid = Gtk.FlowBox()
            grid.set_max_children_per_line(2)
            grid.set_min_children_per_line(1)
            grid.set_selection_mode(Gtk.SelectionMode.NONE)
            grid.set_row_spacing(8); grid.set_column_spacing(8)
            grid.set_homogeneous(True)
            for fix in fixes:
                grid.append(self._make_fix_card(fix))
            sec.append(grid)

        return sec

    def _make_advanced_fix_card(self, icon, title, desc, btn_label, steps):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("fix-card")
        card.set_margin_top(2); card.set_margin_bottom(2)
        card.set_margin_start(2); card.set_margin_end(2)

        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        top_row.set_margin_start(12); top_row.set_margin_top(12); top_row.set_margin_end(12)

        icon_lbl = Gtk.Label(label=icon)
        icon_lbl.add_css_class("fix-icon")

        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        text_box.set_hexpand(True)
        name_lbl = Gtk.Label(label=title)
        name_lbl.add_css_class("fix-name"); name_lbl.set_halign(Gtk.Align.START)
        desc_lbl = Gtk.Label(label=desc)
        desc_lbl.add_css_class("fix-desc"); desc_lbl.set_halign(Gtk.Align.START)
        desc_lbl.set_wrap(True)
        text_box.append(name_lbl); text_box.append(desc_lbl)

        btn = Gtk.Button(label=btn_label)
        btn.add_css_class("btn-advanced")
        btn.set_valign(Gtk.Align.CENTER)
        btn.connect("clicked", lambda _, s=steps, b=btn: self._on_advanced_fix(s, b))
        self._gate_sudo_button(btn)

        top_row.append(icon_lbl); top_row.append(text_box); top_row.append(btn)
        card.append(top_row)

        sep = Gtk.Separator(); sep.add_css_class("dim-sep")
        sep.set_margin_start(12); sep.set_margin_end(12)
        card.append(sep)

        # Step list preview
        step_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        step_box.set_margin_start(16); step_box.set_margin_bottom(12)
        step_box.set_margin_end(12)
        for i, step in enumerate(steps[:5]):
            lbl = Gtk.Label(label=f"  {step}")
            lbl.add_css_class("app-pkg"); lbl.set_halign(Gtk.Align.START)
            step_box.append(lbl)
        if len(steps) > 5:
            more = Gtk.Label(label=f"  … and {len(steps)-5} more steps")
            more.add_css_class("app-pkg"); more.set_halign(Gtk.Align.START)
            step_box.append(more)
        card.append(step_box)
        return card

    # ─── System File Integrity scan ──────────────────────────────────────────
    def _make_sfi_scan_card(self):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("fix-card")
        card.set_margin_top(2); card.set_margin_bottom(2)
        card.set_margin_start(2); card.set_margin_end(2)

        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        top_row.set_margin_start(12); top_row.set_margin_top(12); top_row.set_margin_end(12)
        top_row.set_margin_bottom(12)

        icon_lbl = Gtk.Label(label="🩹")
        icon_lbl.add_css_class("fix-icon")

        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        text_box.set_hexpand(True)
        name_lbl = Gtk.Label(label="System File Integrity Scan")
        name_lbl.add_css_class("fix-name"); name_lbl.set_halign(Gtk.Align.START)
        desc_lbl = Gtk.Label(
            label="Finds missing or modified package files via pacman -Qkk, "
                  "then lets you pick exactly what to repair.")
        desc_lbl.add_css_class("fix-desc"); desc_lbl.set_halign(Gtk.Align.START)
        desc_lbl.set_wrap(True)
        text_box.append(name_lbl); text_box.append(desc_lbl)

        btn = Gtk.Button(label="Scan")
        btn.add_css_class("sfi-scan-btn")
        btn.set_valign(Gtk.Align.CENTER)
        btn.connect("clicked", lambda _, b=btn: self._on_sfi_scan_clicked(b))
        self._gate_sudo_button(btn)
        self._sfi_scan_btn = btn

        top_row.append(icon_lbl); top_row.append(text_box); top_row.append(btn)
        card.append(top_row)
        return card

    def _on_sfi_scan_clicked(self, btn):
        if not self._require_sudo():
            return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err")
            return
        operation_id = self._operation_manager.start("integrity_scan", read_only=True)
        if operation_id is None:
            self._term_write("[busy] a conflicting operation is active.\n", "err")
            return
        btn.set_label("Scanning…")
        btn.set_sensitive(False)
        self._show_task("Scanning system file integrity (pacman -Qkk)…")
        self._term_write("\n--- System File Integrity Scan ---\n", "info")
        self._term_write("$ pacman -Qkk\n", "cmd_echo")
        self._running = True
        threading.Thread(target=self._sfi_scan_thread,
                         args=(btn, operation_id), daemon=True).start()

    def _sfi_scan_thread(self, btn, operation_id=None):
        missing, modified = [], []
        try:
            proc = subprocess.run(
                ["pacman", "-Qkk"], capture_output=True, text=True, timeout=180)
            # pacman -Qkk exits non-zero whenever *any* package reports an
            # issue — that's expected and not a real failure, so we parse
            # stdout regardless of returncode.
            for line in proc.stdout.splitlines():
                line = line.strip()
                if not line or ":" not in line:
                    continue
                # Typical line: "pkgname: /path/to/file (reason...)"
                pkg, rest = line.split(":", 1)
                pkg = pkg.strip()
                rest = rest.strip()
                if not rest.startswith("/"):
                    continue  # not a "<pkg>: <path> (...)" line — skip
                if "(" in rest:
                    path, reason = rest.split("(", 1)
                    reason = reason.rstrip(")").strip().lower()
                else:
                    path, reason = rest, ""
                path = path.strip()
                entry = {"pkg": pkg, "path": path, "reason": reason}
                if "no such file" in reason or "missing" in reason:
                    missing.append(entry)
                else:
                    modified.append(entry)
        except Exception as exc:
            GLib.idle_add(self._sfi_scan_failed, btn, str(exc), operation_id)
            return
        GLib.idle_add(self._sfi_scan_done, btn, missing, modified, operation_id)

    def _sfi_scan_failed(self, btn, err, operation_id=None):
        self._operation_manager.finish(operation_id, False)
        self._running = False
        btn.set_label("Scan")
        btn.set_sensitive(True)
        self._term_write(f"[error running pacman -Qkk: {err}]\n", "err")
        self._term_write("$ ", "prompt")

    def _sfi_scan_done(self, btn, missing, modified, operation_id=None):
        self._operation_manager.finish(operation_id, True)
        self._running = False
        btn.set_label("Scan")
        btn.set_sensitive(True)
        total = len(missing) + len(modified)
        self._term_write(
            f"Scan complete — {len(missing)} missing file(s), "
            f"{len(modified)} modified file(s).\n",
            "ok" if total == 0 else "info")
        self._term_write("$ ", "prompt")
        self._log_history("fix", "System File Integrity Scan",
                           f"{len(missing)} missing, {len(modified)} modified")
        self._show_sfi_results_overlay(missing, modified)

    def _show_sfi_results_overlay(self, missing, modified):
        """Overlay report: checkable missing-file rows (safe to repair) and
        read-only modified-file rows (never auto-repaired — could be the
        user's own intentional config changes, so we only ever inform)."""
        overlay = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        overlay.set_halign(Gtk.Align.FILL); overlay.set_valign(Gtk.Align.FILL)
        overlay.set_hexpand(True); overlay.set_vexpand(True)
        overlay.set_size_request(1, 1)
        overlay.add_css_class("sfi-backdrop")

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.add_css_class("sfi-card")
        card.set_halign(Gtk.Align.CENTER); card.set_valign(Gtk.Align.CENTER)
        card.set_size_request(560, -1)

        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title_row.add_css_class("sfi-title-row")
        ti_icon = Gtk.Label(label="🩹"); ti_icon.add_css_class("sfi-title-icon")
        ti_lbl = Gtk.Label(label="System File Integrity Report")
        ti_lbl.add_css_class("sfi-title")
        title_row.append(ti_icon); title_row.append(ti_lbl)
        card.append(title_row)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(360)
        scroll.set_max_content_height(480)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.add_css_class("sfi-scroll-body")
        scroll.set_child(body)

        # Checkboxes for missing-file rows, keyed by (pkg, path) so repair
        # can dedupe cleanly onto unique package names afterward.
        checkboxes = []  # list of (Gtk.CheckButton, pkg, kind)

        miss_lbl = Gtk.Label(label=f"Missing Files ({len(missing)}) 🟢")
        miss_lbl.add_css_class("sfi-section-label-missing"); miss_lbl.set_halign(Gtk.Align.START)
        body.append(miss_lbl)
        if not missing:
            e = Gtk.Label(label="No missing files found.")
            e.add_css_class("sfi-empty-label"); e.set_halign(Gtk.Align.START)
            body.append(e)
        for entry in missing:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.add_css_class("sfi-row")
            cb = Gtk.CheckButton()
            cb.set_active(False)  # user picks what to repair — nothing pre-selected
            cb.set_valign(Gtk.Align.START)
            checkboxes.append((cb, entry["pkg"], "missing"))
            path_lbl = Gtk.Label(label=entry["path"])
            path_lbl.add_css_class("sfi-file-path"); path_lbl.set_halign(Gtk.Align.START)
            path_lbl.set_wrap(True)
            text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            text_box.set_hexpand(True)
            pkg_lbl = Gtk.Label(label=entry["pkg"])
            pkg_lbl.add_css_class("sfi-pkg-name"); pkg_lbl.set_halign(Gtk.Align.START)
            text_box.append(pkg_lbl); text_box.append(path_lbl)
            row.append(cb); row.append(text_box)
            body.append(row)

        mod_lbl = Gtk.Label(label=f"Modified Files ({len(modified)}) 🔴")
        mod_lbl.add_css_class("sfi-section-label-modified"); mod_lbl.set_halign(Gtk.Align.START)
        body.append(mod_lbl)
        if modified:
            warn = Gtk.Label(
                label="⚠ These files differ from the original package version. "
                      "This can be intentional — e.g. a config file you edited "
                      "yourself. Repairing a file here reinstalls the package's "
                      "default version, and any changes you made to it will be "
                      "lost.")
            warn.add_css_class("sfi-modified-warning")
            warn.set_wrap(True); warn.set_halign(Gtk.Align.START); warn.set_xalign(0)
            body.append(warn)
        else:
            e = Gtk.Label(label="No modified files found.")
            e.add_css_class("sfi-empty-label"); e.set_halign(Gtk.Align.START)
            body.append(e)
        for entry in modified:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.add_css_class("sfi-row-modified")
            cb = Gtk.CheckButton()
            cb.set_active(False)  # user picks what to repair — nothing pre-selected
            cb.set_valign(Gtk.Align.START)
            checkboxes.append((cb, entry["pkg"], "modified"))
            warn_icon = Gtk.Label(label="⚠")
            warn_icon.add_css_class("sfi-lock-icon"); warn_icon.set_valign(Gtk.Align.START)
            text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            text_box.set_hexpand(True)
            pkg_lbl = Gtk.Label(label=entry["pkg"])
            pkg_lbl.add_css_class("sfi-pkg-name-modified"); pkg_lbl.set_halign(Gtk.Align.START)
            path_lbl = Gtk.Label(label=entry["path"])
            path_lbl.add_css_class("sfi-file-path-modified"); path_lbl.set_halign(Gtk.Align.START)
            path_lbl.set_wrap(True)
            text_box.append(pkg_lbl); text_box.append(path_lbl)
            row.append(cb); row.append(warn_icon); row.append(text_box)
            body.append(row)

        card.append(scroll)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_row.add_css_class("sfi-btn-row")

        select_all_btn = Gtk.Button(label="Select All")
        select_all_btn.add_css_class("sfi-select-all-btn")

        repair_btn = Gtk.Button(label="Repair Selected")
        repair_btn.add_css_class("sfi-repair-btn")
        repair_btn.set_hexpand(True)
        repair_btn.set_sensitive(bool(missing) or bool(modified))
        self._gate_sudo_button(repair_btn, lambda: bool(missing) or bool(modified))

        close_btn = Gtk.Button(label="Close")
        close_btn.add_css_class("sfi-close-btn")

        btn_row.append(select_all_btn)
        btn_row.append(repair_btn)
        btn_row.append(close_btn)
        card.append(btn_row)

        overlay.append(card)
        self._make_popup_text_selectable(overlay)
        self._stack_overlay.add_overlay(overlay)
        GLib.timeout_add(120, self._clear_popup_text_selection, overlay)

        def all_selected():
            return checkboxes and all(cb.get_active() for cb, _pkg, _kind in checkboxes)

        def on_select_all(_):
            make_active = not all_selected()
            for cb, _pkg, _kind in checkboxes:
                cb.set_active(make_active)
            select_all_btn.set_label("Deselect All" if make_active else "Select All")

        def on_close(_):
            self._stack_overlay.remove_overlay(overlay)

        def on_repair(_):
            # Dedupe to unique package names — if one package is missing 20
            # files we still only want it reinstalled once, in a single
            # combined pacman call together with every other selected pkg.
            selected_pkgs = sorted({pkg for cb, pkg, _kind in checkboxes if cb.get_active()})
            if not selected_pkgs:
                return
            modified_selected = sorted({
                pkg for cb, pkg, kind in checkboxes
                if cb.get_active() and kind == "modified"
            })
            critical = sorted(p for p in selected_pkgs if p in CRITICAL_SYSTEM_PACKAGES)
            self._stack_overlay.remove_overlay(overlay)
            self._sfi_confirm_chain(selected_pkgs, modified_selected, critical)

        select_all_btn.connect("clicked", on_select_all)
        close_btn.connect("clicked", on_close)
        repair_btn.connect("clicked", on_repair)

    def _sfi_confirm_chain(self, selected_pkgs, modified_pkgs, critical_pkgs):
        """Runs the needed confirmation dialogs in sequence (modified-file
        warning, then critical-package warning), then the actual repair.
        Either step is skipped if it doesn't apply to this selection."""
        if modified_pkgs:
            self._show_sfi_modified_confirm(selected_pkgs, modified_pkgs, critical_pkgs)
        elif critical_pkgs:
            self._show_sfi_critical_confirm(selected_pkgs, critical_pkgs)
        else:
            self._run_sfi_repair(selected_pkgs)

    def _show_sfi_modified_confirm(self, selected_pkgs, modified_pkgs, critical_pkgs):
        """Confirmation shown whenever a MODIFIED file is selected for repair
        — reinstalling overwrites the file with the package's default
        version, so anything the user changed in it is lost for good."""
        overlay = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        overlay.set_halign(Gtk.Align.FILL); overlay.set_valign(Gtk.Align.FILL)
        overlay.set_hexpand(True); overlay.set_vexpand(True)
        overlay.set_size_request(1, 1)
        overlay.add_css_class("driver-warn-backdrop")

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.add_css_class("driver-warn-card")
        card.set_halign(Gtk.Align.CENTER); card.set_valign(Gtk.Align.CENTER)
        card.set_size_request(480, -1)

        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title_row.add_css_class("driver-warn-title-row")
        warn_icon = Gtk.Label(label="⚠️")
        warn_icon.add_css_class("driver-warn-icon")
        title_lbl = Gtk.Label(label="Modified Files Selected")
        title_lbl.add_css_class("driver-warn-title")
        title_row.append(warn_icon); title_row.append(title_lbl)
        card.append(title_row)

        body_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body_box.add_css_class("driver-warn-body")
        pkg_list_str = ", ".join(modified_pkgs)
        lines = [
            (f"{pkg_list_str} — you selected file(s) that were modified, "
             "not just missing.",
             "driver-warn-line-red"),
            ("These may be config files you (or something you installed) "
             "changed on purpose. Repairing them reinstalls the package's "
             "original version, and any changes will be permanently lost.",
             "driver-warn-line"),
            ("Continue only if you're sure you want to reset them.",
             "driver-warn-line"),
        ]
        for text, css in lines:
            lbl = Gtk.Label(label=text)
            lbl.add_css_class(css)
            lbl.set_wrap(True); lbl.set_halign(Gtk.Align.START)
            lbl.set_xalign(0)
            body_box.append(lbl)
        card.append(body_box)

        sep = Gtk.Separator(); sep.add_css_class("driver-warn-sep")
        card.append(sep)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        btn_row.add_css_class("driver-warn-btn-row")

        cancel_btn = Gtk.Button(label="Cancel")
        cancel_btn.add_css_class("driver-warn-cancel-btn")
        cancel_btn.set_hexpand(True)

        confirm_btn = Gtk.Button(label="Yes, Reset Them")
        confirm_btn.add_css_class("driver-warn-proceed-btn")
        confirm_btn.set_hexpand(True)

        btn_row.append(cancel_btn); btn_row.append(confirm_btn)
        card.append(btn_row)

        overlay.append(card)
        self._stack_overlay.add_overlay(overlay)

        def on_cancel(_):
            self._stack_overlay.remove_overlay(overlay)
            self._term_write("Repair cancelled — modified files not confirmed.\n", "dim")
            self._term_write("$ ", "prompt")

        def on_confirm(_):
            self._stack_overlay.remove_overlay(overlay)
            if critical_pkgs:
                self._show_sfi_critical_confirm(selected_pkgs, critical_pkgs)
            else:
                self._run_sfi_repair(selected_pkgs)

        cancel_btn.connect("clicked", on_cancel)
        confirm_btn.connect("clicked", on_confirm)


    def _show_sfi_critical_confirm(self, selected_pkgs, critical_pkgs):
        """Extra, explicit confirmation before touching kernel/glibc/systemd/etc.
        A bad reinstall of one of these has a much bigger blast radius than an
        ordinary library, so this step exists purely to slow the user down."""
        overlay = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        overlay.set_halign(Gtk.Align.FILL); overlay.set_valign(Gtk.Align.FILL)
        overlay.set_hexpand(True); overlay.set_vexpand(True)
        overlay.set_size_request(1, 1)
        overlay.add_css_class("driver-warn-backdrop")

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.add_css_class("driver-warn-card")
        card.set_halign(Gtk.Align.CENTER); card.set_valign(Gtk.Align.CENTER)
        card.set_size_request(480, -1)

        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title_row.add_css_class("driver-warn-title-row")
        warn_icon = Gtk.Label(label="⚠️")
        warn_icon.add_css_class("driver-warn-icon")
        title_lbl = Gtk.Label(label="Critical System Package")
        title_lbl.add_css_class("driver-warn-title")
        title_row.append(warn_icon); title_row.append(title_lbl)
        card.append(title_row)

        body_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body_box.add_css_class("driver-warn-body")
        pkg_list_str = ", ".join(critical_pkgs)
        lines = [
            (f"{pkg_list_str} — this is a critical system package.",
             "driver-warn-line-red"),
            ("Reinstalling it is normally safe, but an interrupted download "
             "or a bad mirror at the wrong moment could leave your system "
             "unbootable.",
             "driver-warn-line"),
            ("Are you absolutely sure you want to reinstall it?",
             "driver-warn-line"),
        ]
        for text, css in lines:
            lbl = Gtk.Label(label=text)
            lbl.add_css_class(css)
            lbl.set_wrap(True); lbl.set_halign(Gtk.Align.START)
            lbl.set_xalign(0)
            body_box.append(lbl)
        card.append(body_box)

        sep = Gtk.Separator(); sep.add_css_class("driver-warn-sep")
        card.append(sep)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        btn_row.add_css_class("driver-warn-btn-row")

        cancel_btn = Gtk.Button(label="Cancel")
        cancel_btn.add_css_class("driver-warn-cancel-btn")
        cancel_btn.set_hexpand(True)

        confirm_btn = Gtk.Button(label="Yes, Reinstall")
        confirm_btn.add_css_class("driver-warn-proceed-btn")
        confirm_btn.set_hexpand(True)

        btn_row.append(cancel_btn); btn_row.append(confirm_btn)
        card.append(btn_row)

        overlay.append(card)
        self._stack_overlay.add_overlay(overlay)

        def on_cancel(_):
            self._stack_overlay.remove_overlay(overlay)
            self._term_write("Repair cancelled — critical package not confirmed.\n", "dim")
            self._term_write("$ ", "prompt")

        def on_confirm(_):
            self._stack_overlay.remove_overlay(overlay)
            self._run_sfi_repair(selected_pkgs)

        cancel_btn.connect("clicked", on_cancel)
        confirm_btn.connect("clicked", on_confirm)

    def _run_sfi_repair(self, selected_pkgs):
        """Reinstall every selected package in a single pacman call — never
        one call per package, so a package missing 20 files only gets
        reinstalled once."""
        if not self._require_sudo():
            return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err")
            return
        selected_pkgs = self._validated_package_targets(selected_pkgs)
        if selected_pkgs is None:
            self._term_write("Invalid package identifier; no packages were repaired.\n", "err")
            return
        pkgs_str = " ".join(selected_pkgs)
        cmd = ["sudo", "-A", "pacman", "-S", "--needed", "--noconfirm",
               "--", *selected_pkgs]
        self._term_write(f"\n--- Repairing {len(selected_pkgs)} package(s) ---\n", "info")
        self._term_write(f"$ {cmd}\n", "cmd_echo")
        self._show_task(f"Repairing: {pkgs_str}")

        self._run_internal_command(cmd)

    def _build_drivers_section(self):
        detect_btn = Gtk.Button(label="Detect GPU and Driver Version")
        detect_btn.add_css_class("batch-btn")
        detect_btn.connect("clicked", lambda _: self._detect_gpu(show_popup=True))
        self._gate_sudo_button(detect_btn)
        self._gpu_detect_btn = detect_btn

        install_btn = Gtk.Button(label="Install detected GPU drivers")
        install_btn.add_css_class("batch-btn")
        install_btn.connect("clicked", lambda _, b=install_btn: self._on_install_detected_gpu_drivers(b))
        self._gate_sudo_button(install_btn, lambda: bool(self._gpu_detected_devices))
        self._driver_install_btn = install_btn

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        actions.append(detect_btn)
        actions.append(install_btn)

        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sec.append(self._section_header("HARDWARE", "GPU Drivers", actions))

        self._gpu_detect_label = Gtk.Label(label="")
        self._gpu_detect_label.add_css_class("app-pkg")
        self._gpu_detect_label.set_halign(Gtk.Align.START)
        self._gpu_detect_label.set_visible(False)
        sec.append(self._gpu_detect_label)

        grid = Gtk.FlowBox()
        grid.set_max_children_per_line(1); grid.set_min_children_per_line(1)
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_row_spacing(8); grid.set_column_spacing(8)
        grid.set_homogeneous(True)
        for drv in DRIVERS:
            grid.append(self._make_driver_card(drv))
        sec.append(grid)

        # Auto-detect on first build of this section
        self._defer_until_ready(self._detect_gpu)
        return sec

    def _make_driver_card(self, drv):
        outer = Gtk.Box(); outer.set_hexpand(True)
        outer.set_margin_top(1); outer.set_margin_bottom(1)
        outer.set_margin_start(1); outer.set_margin_end(1)
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        card.add_css_class("app-card"); card.set_hexpand(True)

        icon_lbl = Gtk.Label(label=drv["icon"])
        icon_lbl.add_css_class("app-icon-label")
        icon_lbl.set_margin_start(10); icon_lbl.set_margin_top(8); icon_lbl.set_margin_bottom(8)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        info.set_hexpand(True)
        name_lbl = Gtk.Label(label=drv["name"])
        name_lbl.add_css_class("app-name"); name_lbl.set_halign(Gtk.Align.START)
        desc_lbl = Gtk.Label(label=drv["desc"])
        desc_lbl.add_css_class("app-pkg"); desc_lbl.set_halign(Gtk.Align.START)
        desc_lbl.set_wrap(True)
        status_lbl = Gtk.Label(label="GPU not detected")
        status_lbl.add_css_class("app-pkg"); status_lbl.set_halign(Gtk.Align.START)
        self._driver_status_lbls[drv["vendor"]] = status_lbl
        info.append(name_lbl); info.append(desc_lbl); info.append(status_lbl)

        card.append(icon_lbl); card.append(info)
        outer.append(card)
        return outer

    def _detect_gpu(self, show_popup=False):
        threading.Thread(
            target=self._detect_gpu_thread, args=(show_popup,), daemon=True
        ).start()
        return False  # for GLib.idle_add one-shot

    def _detect_gpu_thread(self, show_popup=False):
        detected = []
        try:
            result = subprocess.run(
                ["lspci", "-nnk"], capture_output=True, text=True, timeout=5)
            current_gpu = None
            for line in result.stdout.splitlines():
                if line[:1].isspace():
                    if current_gpu is not None and "Kernel driver in use:" in line:
                        current_gpu[2] = line.split("Kernel driver in use:", 1)[1].strip()
                    continue

                current_gpu = None
                lower = line.lower()
                if not any(kind in lower for kind in (
                    "vga compatible controller", "3d controller", "display controller"
                )):
                    continue
                if "nvidia" in lower:
                    vendor = "nvidia"
                elif "advanced micro devices" in lower or "amd/ati" in lower or "radeon" in lower:
                    vendor = "amd"
                elif "intel" in lower:
                    vendor = "intel"
                else:
                    continue

                model = line.split(": ", 1)[-1]
                model = _re.sub(r"\s*\[[0-9a-fA-F]{4}:[0-9a-fA-F]{4}\]", "", model)
                model = _re.sub(r"\s*\(rev [^)]+\)", "", model).strip()
                current_gpu = [vendor, model, "", ""]
                detected.append(current_gpu)
            for device in detected:
                vendor, _model, kernel_driver, _version = device
                version = ""
                if kernel_driver:
                    try:
                        info = subprocess.run(
                            ["modinfo", "-F", "version", kernel_driver],
                            capture_output=True, text=True, timeout=3,
                        )
                        version = info.stdout.strip() if info.returncode == 0 else ""
                    except Exception:
                        pass
                if vendor == "nvidia":
                    try:
                        info = subprocess.run(
                            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
                            capture_output=True, text=True, timeout=3,
                        )
                        if info.returncode == 0 and info.stdout.strip():
                            version = info.stdout.splitlines()[0].strip()
                    except Exception:
                        pass
                device[3] = version
        except Exception:
            pass
        GLib.idle_add(self._apply_gpu_detection, detected, show_popup)

    def _apply_gpu_detection(self, devices=None, show_popup=False):
        self._gpu_detected_devices = devices or []
        self._gpu_detected_models = [model for _vendor, model, _driver, _version in self._gpu_detected_devices]
        detected_vendors = {v for v, _model, _driver, _version in self._gpu_detected_devices}
        if self._gpu_detected_devices:
            model_text = ", ".join(self._gpu_detected_models)
            self._gpu_detect_label.set_label(
                f"🔍 Detected GPU(s): {model_text}  ·  CachyOS will choose a matching driver profile")
        else:
            self._gpu_detect_label.set_label(
                "🔍 Could not detect a supported graphics controller with lspci")
        self._gpu_detect_label.set_visible(True)
        for v, status_lbl in self._driver_status_lbls.items():
            if v in detected_vendors:
                details = ", ".join(
                    f"{model} (driver: {driver or 'not reported'})"
                    for detected_vendor, model, driver, _version in self._gpu_detected_devices
                    if detected_vendor == v
                )
                status_lbl.set_label(f"Detected: {details} · CachyOS profile matched by hardware ID")
            else:
                status_lbl.set_label("No matching GPU detected")
        self._refresh_package_action_sensitivity()
        if show_popup:
            self._show_gpu_info_popup()

    def _show_gpu_info_popup(self):
        if self._gpu_detected_devices:
            profile_names = {
                "nvidia": "NVIDIA profile selected for this GPU model",
                "amd": "AMD Mesa profile",
                "intel": "Intel graphics profile",
            }
            details = []
            for vendor, model, kernel_driver, version in self._gpu_detected_devices:
                driver_text = kernel_driver or "not currently reported by the kernel"
                details.append(
                    f"{model}\nCurrent kernel driver: {driver_text}\n"
                    f"Driver version: {version or 'not reported by the system'}\n"
                    f"CachyOS profile: {profile_names.get(vendor, 'automatic hardware profile')}"
                )
            body = "\n\n".join(details)
        else:
            body = "No supported GPU or current kernel driver was found by lspci."

        dlg = Adw.AlertDialog.new("Detected GPU and Driver Information", "")
        dlg.set_extra_child(self._selectable_popup_text(body))
        dlg.add_response("close", "Close")
        dlg.set_default_response("close")
        dlg.set_close_response("close")
        self._present_modal_popup(dlg)

    def _on_install_detected_gpu_drivers(self, btn):
        if not self._require_sudo(): return
        if not self._gpu_detected_devices:
            self._term_write("Detect a GPU before installing its driver profile.\n", "err")
            return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        self._show_driver_warning(btn)

    def _get_distro_info(self):
        info = {}
        try:
            with open("/etc/os-release", encoding="utf-8") as release_file:
                for line in release_file:
                    if "=" not in line or line.startswith("#"):
                        continue
                    key, value = line.rstrip().split("=", 1)
                    info[key] = value.strip().strip('"').strip("'")
        except OSError:
            pass
        distro_id = info.get("ID", "").lower()
        pretty_name = info.get("PRETTY_NAME", distro_id.title() or "this Linux distribution")
        return distro_id == "cachyos", pretty_name

    def _show_driver_warning(self, btn):
        is_cachyos, distro_name = self._get_distro_info()
        # ── Overlay backdrop ──────────────────────────────────────────────────
        overlay = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        overlay.set_valign(Gtk.Align.FILL)
        overlay.set_halign(Gtk.Align.FILL)
        overlay.set_hexpand(True)
        overlay.set_vexpand(True)
        # Force it to always request the full available size
        overlay.set_size_request(1, 1)
        overlay.add_css_class("driver-warn-backdrop")

        # ── Dialog card ───────────────────────────────────────────────────────
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.add_css_class("driver-warn-card")
        card.set_halign(Gtk.Align.CENTER); card.set_valign(Gtk.Align.CENTER)
        card.set_size_request(480, -1)   # fixed width; height auto

        # Warning icon + title
        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title_row.add_css_class("driver-warn-title-row")
        warn_icon = Gtk.Label(label="⚠️")
        warn_icon.add_css_class("driver-warn-icon")
        warning_title = "Warning: CachyOS detected" if is_cachyos else f"Warning: {distro_name} detected"
        title_lbl = Gtk.Label(label=warning_title)
        title_lbl.add_css_class("driver-warn-title")
        title_row.append(warn_icon); title_row.append(title_lbl)
        card.append(title_row)

        # Body text
        body_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body_box.add_css_class("driver-warn-body")

        if is_cachyos:
            lines = [
                ("🐧  CachyOS installs the GPU drivers it needs by default. If your graphics are working, you usually do not need to install them again.",
                 "driver-warn-line-red"),
                ("Only continue if you know what you are doing — for example, if you changed your GPU or are fixing a driver problem — and understand that you do so at your own risk; a wrong driver change can stop graphics from starting.",
                 "driver-warn-line-red"),
                ("CachyOS will apply matching profiles to every detected GPU. A reboot may be required afterward.",
                 "driver-warn-line"),
            ]
        else:
            lines = [
                (f"Before continuing, check whether {distro_name} provides its own GPU driver installation method and use its official instructions when available.",
                 "driver-warn-line-red"),
                ("NEXIS uses CachyOS chwd hardware profiles. Only continue if chwd is installed and compatible with your distribution, you know what you are doing, and accept the risk that a driver change can stop graphics from starting.",
                 "driver-warn-line-red"),
                (f"Detected distribution: {distro_name}.", "driver-warn-line"),
            ]
        for text, css in lines:
            lbl = Gtk.Label(label=text)
            lbl.add_css_class(css)
            lbl.set_wrap(True); lbl.set_halign(Gtk.Align.START)
            lbl.set_xalign(0)
            body_box.append(lbl)

        if self._gpu_detected_devices:
            detected_model = ", ".join(self._gpu_detected_models)
            detected_lbl = Gtk.Label(
                label=(f"Detected GPU(s): {detected_model}\n"
                       "CachyOS will select the supported profile using each GPU's PCI ID.\n"
                       "This covers model-appropriate NVIDIA, AMD, and Intel profiles."),
                xalign=0,
                wrap=True,
            )
            detected_lbl.add_css_class("driver-warn-line")
            body_box.append(detected_lbl)

        card.append(body_box)

        # Separator
        sep = Gtk.Separator(); sep.add_css_class("driver-warn-sep")
        card.append(sep)

        # Buttons row
        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        btn_row.add_css_class("driver-warn-btn-row")

        cancel_btn = Gtk.Button(label="Cancel — Check first")
        cancel_btn.add_css_class("driver-warn-cancel-btn")
        cancel_btn.set_hexpand(True)

        proceed_btn = Gtk.Button(label="Continue — I know what I’m doing")
        proceed_btn.add_css_class("driver-warn-proceed-btn")
        proceed_btn.set_hexpand(True)

        btn_row.append(cancel_btn)
        btn_row.append(proceed_btn)
        card.append(btn_row)

        overlay.append(card)
        self._make_popup_text_selectable(overlay)

        # Attach overlay to main window content area
        # We wrap the current content in a Gtk.Overlay widget temporarily
        # Strategy: push overlay into a top-level stack page
        self._driver_warn_overlay = overlay
        self._stack_overlay.add_overlay(overlay)
        GLib.timeout_add(120, self._clear_popup_text_selection, overlay)

        def on_cancel(_):
            self._stack_overlay.remove_overlay(overlay)

        def on_proceed(_):
            self._stack_overlay.remove_overlay(overlay)
            self._do_install_driver(btn, is_cachyos)

        cancel_btn.connect("clicked", on_cancel)
        proceed_btn.connect("clicked", on_proceed)

    def _do_install_driver(self, btn, is_cachyos):
        if not self._require_sudo(): return
        if not shutil.which("chwd"):
            self._term_write("CachyOS hardware detection (chwd) is not installed. Use your distribution's GPU driver tool instead.\n", "err")
            return
        if not is_cachyos:
            self._term_write("This NEXIS driver installer uses CachyOS chwd profiles and is intended for CachyOS. Use your distribution's official GPU driver tool.\n", "err")
            return
        btn.set_label("…")
        for cls in ("btn-install", "btn-error", "btn-done"):
            btn.remove_css_class(cls)
        btn.add_css_class("btn-installing"); btn.set_sensitive(False)

        classes = ("0300", "0302", "0380")
        commands = [["sudo", "-A", "chwd", "--autoconfigure", class_id]
                    for class_id in classes]
        self._term_write("\n--- Installing CachyOS GPU driver profiles ---\n", "info")
        self._show_download_banner("Installing matching GPU driver profiles…", determinate=False)

        def done(ok):
            self._finish_download_banner(success=ok)
            btn.remove_css_class("btn-installing")
            if ok:
                btn.set_label("Drivers configured")
                btn.add_css_class("btn-done"); btn.set_sensitive(False)
                self._term_write(
                    "⚠  Reboot may be required for driver changes to take effect.\n", "info")
            else:
                btn.set_label("Retry")
                btn.add_css_class("btn-error"); btn.set_sensitive(self.sudo_ok)

        self._run_internal_command_sequence(commands, on_done=done)

    # ─── Performance tools section ────────────────────────────────────────────
    def _build_performance_section(self):
        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sec.append(self._section_header("TUNING", "Performance Tools"))

        grid = Gtk.FlowBox()
        grid.set_max_children_per_line(2); grid.set_min_children_per_line(1)
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_row_spacing(8); grid.set_column_spacing(8)
        grid.set_homogeneous(True)
        grid.append(self._make_gamemode_card())
        sec.append(grid)
        return sec

    def _make_gamemode_card(self):
        outer = Gtk.Box(); outer.set_hexpand(True)
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        card.add_css_class("fix-card"); card.set_hexpand(True)

        icon_lbl = Gtk.Label(label="🚀")
        icon_lbl.add_css_class("fix-icon")
        icon_lbl.set_margin_start(12); icon_lbl.set_margin_top(12); icon_lbl.set_margin_bottom(12)

        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        text.set_hexpand(True)
        name_lbl = Gtk.Label(label="Enable Gamemode")
        name_lbl.add_css_class("fix-name"); name_lbl.set_halign(Gtk.Align.START)
        desc_lbl = Gtk.Label(label="Install + add user to gamemode group")
        desc_lbl.add_css_class("fix-desc"); desc_lbl.set_halign(Gtk.Align.START)
        text.append(name_lbl); text.append(desc_lbl)

        btn = Gtk.Button(label="Run")
        btn.add_css_class("btn-fix"); btn.set_valign(Gtk.Align.CENTER)
        btn.set_margin_end(12)
        btn.connect("clicked", self._on_enable_gamemode)
        self._gate_sudo_button(btn)
        self._gamemode_btn = btn

        card.append(icon_lbl); card.append(text); card.append(btn)
        outer.append(card)
        return outer

    def _on_enable_gamemode(self, btn):
        if not self._require_sudo(): return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        btn.set_label("…")
        btn.remove_css_class("btn-fix"); btn.add_css_class("btn-fix-running")
        btn.set_sensitive(False)
        self._term_write("\n--- Enabling Gamemode ---\n", "info")
        self._run_gamemode_setup(btn)

    def _run_gamemode_setup(self, btn):
        """Install Gamemode and configure the current user's group membership."""
        try:
            import pwd
            username = pwd.getpwuid(os.getuid()).pw_name
        except (ImportError, KeyError, OSError) as exc:
            self._term_write(f"Could not determine the current user: {exc}\n", "err")
            btn.set_label("Run"); btn.remove_css_class("btn-fix-running")
            btn.add_css_class("btn-fix"); btn.set_sensitive(True)
            return
        if not re.fullmatch(r"[a-z_][a-z0-9_-]*[$]?", username):
            self._term_write("Current username is not a valid system account name.\n", "err")
            btn.set_label("Run"); btn.remove_css_class("btn-fix-running")
            btn.add_css_class("btn-fix"); btn.set_sensitive(True)
            return

        required_commands = [
            ["sudo", "-A", "pacman", "-S", "--needed", "--noconfirm",
             "gamemode", "lib32-gamemode"],
            ["sudo", "-A", "usermod", "-aG", "gamemode", username],
        ]

        def finish(success, service_started=None):
            if success:
                btn.set_label("Done"); btn.remove_css_class("btn-fix-running")
                btn.add_css_class("btn-done"); btn.set_sensitive(False)
                self._term_write(
                    "Gamemode packages and group membership are configured. "
                    "Log out and back in for group changes to take effect.\n", "ok")
                if service_started is False:
                    self._term_write(
                        "The optional per-user gamemoded service could not be enabled.\n", "err")
            else:
                btn.set_label("Run"); btn.remove_css_class("btn-fix-running")
                btn.add_css_class("btn-fix"); btn.set_sensitive(True)
                self._term_write("Gamemode setup stopped after a required command failed.\n", "err")

        def required_done(success):
            if not success:
                finish(False)
                return
            service_command = ["systemctl", "--user", "enable", "--now", "gamemoded"]
            self._run_internal_command(
                service_command,
                on_done=lambda service_ok: finish(True, service_ok))

        self._run_internal_command_sequence(required_commands, on_done=required_done)

    # ─── Services manager section ────────────────────────────────────────────
    def _build_services_section(self):
        refresh_btn = Gtk.Button(label="Refresh status")
        refresh_btn.add_css_class("check-btn")
        refresh_btn.connect("clicked", lambda _: self._refresh_services())
        self._gate_sudo_button(refresh_btn)

        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sec.append(self._section_header("DAEMONS", "Services Manager", refresh_btn))

        grid = Gtk.FlowBox()
        grid.set_max_children_per_line(1); grid.set_min_children_per_line(1)
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_row_spacing(8); grid.set_column_spacing(8)
        grid.set_homogeneous(True)
        for svc in SERVICES:
            grid.append(self._make_service_card(svc))
        sec.append(grid)

        self._defer_until_ready(self._refresh_services)
        return sec

    def _make_service_card(self, svc):
        outer = Gtk.Box(); outer.set_hexpand(True)
        outer.set_margin_top(1); outer.set_margin_bottom(1)
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        card.add_css_class("app-card"); card.set_hexpand(True)

        icon_lbl = Gtk.Label(label=svc["icon"])
        icon_lbl.add_css_class("app-icon-label")
        icon_lbl.set_margin_start(10); icon_lbl.set_margin_top(8); icon_lbl.set_margin_bottom(8)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        info.set_hexpand(True)
        name_lbl = Gtk.Label(label=svc["name"])
        name_lbl.add_css_class("app-name"); name_lbl.set_halign(Gtk.Align.START)
        desc_lbl = Gtk.Label(label=svc["desc"])
        desc_lbl.add_css_class("app-pkg"); desc_lbl.set_halign(Gtk.Align.START)
        info.append(name_lbl); info.append(desc_lbl)

        status_lbl = Gtk.Label(label="…")
        status_lbl.add_css_class("svc-status-unknown")
        status_lbl.set_valign(Gtk.Align.CENTER); status_lbl.set_margin_end(8)

        btn = Gtk.Button(label="…")
        btn.add_css_class("btn-svc-start")
        btn.set_valign(Gtk.Align.CENTER); btn.set_margin_end(10)
        btn.set_sensitive(False)
        btn.connect("clicked", lambda _, u=svc["unit"], b=btn, s=status_lbl:
                    self._on_toggle_service_v7(u, b, s))
        self._gate_sudo_button(btn)

        with self._service_widgets_lock:
            self._service_widgets[svc["unit"]] = {"status": status_lbl, "btn": btn}

        card.append(icon_lbl); card.append(info); card.append(status_lbl); card.append(btn)
        outer.append(card)
        return outer

    def _refresh_services(self):
        threading.Thread(target=self._refresh_services_thread, daemon=True).start()
        return False  # one-shot when used with GLib.idle_add

    def _refresh_services_thread(self):
        results = {}
        for svc in SERVICES:
            unit = svc["unit"]
            try:
                r = subprocess.run(["systemctl", "is-active", unit],
                                    capture_output=True, text=True, timeout=5)
                state = r.stdout.strip()
                results[unit] = "active" if state == "active" else "inactive"
            except Exception:
                results[unit] = "unknown"
        GLib.idle_add(self._apply_service_status, results)

    def _apply_service_status(self, results):
        for unit, state in results.items():
            with self._service_widgets_lock:
                widgets = self._service_widgets.get(unit)
            if not widgets: continue
            status_lbl, btn = widgets["status"], widgets["btn"]
            # A page rebuild can detach the old card before this idle callback.
            if status_lbl.get_root() is None or btn.get_root() is None:
                continue
            for cls in ("svc-status-active", "svc-status-inactive", "svc-status-unknown"):
                status_lbl.remove_css_class(cls)
            if state == "active":
                status_lbl.set_label("● Active")
                status_lbl.add_css_class("svc-status-active")
                btn.set_label("Stop")
                for cls in ("btn-svc-start",): btn.remove_css_class(cls)
                btn.add_css_class("btn-svc-stop")
            elif state == "inactive":
                status_lbl.set_label("○ Inactive")
                status_lbl.add_css_class("svc-status-inactive")
                btn.set_label("Start")
                for cls in ("btn-svc-stop",): btn.remove_css_class(cls)
                btn.add_css_class("btn-svc-start")
            else:
                status_lbl.set_label("? Unknown")
                status_lbl.add_css_class("svc-status-unknown")
                btn.set_label("Start")
                btn.add_css_class("btn-svc-start")
            btn.set_sensitive(self.sudo_ok)

    def _on_toggle_service(self, unit, btn, status_lbl):
        if not self._require_sudo(): return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        starting = btn.get_label() == "Start"
        action = "start" if starting else "stop"
        btn.set_label("…"); btn.set_sensitive(False)
        cmd = ["sudo", "-A", "systemctl", action, unit]
        self._term_write(f"\n--- {action.capitalize()}ing {unit} ---\n", "info")
        self._term_write(f"$ {shlex.join(cmd)}\n", "cmd_echo")

        def done(ok):
            self._refresh_services_single(unit)

        self._run_internal_command(cmd, on_done=done)

    def _refresh_services_single(self, unit):
        def worker():
            try:
                r = subprocess.run(["systemctl", "is-active", unit],
                                    capture_output=True, text=True, timeout=5)
                state = "active" if r.stdout.strip() == "active" else "inactive"
            except Exception:
                state = "unknown"
            GLib.idle_add(self._apply_service_status, {unit: state})
        self._start_tracked_worker(worker, name=f"nexis-service-status-{unit}")

    # ─── Terminal panel ───────────────────────────────────────────────────────
    def _build_terminal(self):
        wrapper = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        wrapper.add_css_class("terminal-wrapper")

        # Title bar (always visible, even when output is collapsed)
        titlebar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        titlebar.add_css_class("terminal-titlebar")
        for cls in ("terminal-dot-red", "terminal-dot-yellow", "terminal-dot-green"):
            d = Gtk.Box(); d.add_css_class(cls); d.set_valign(Gtk.Align.CENTER)
            if cls == "terminal-dot-red": d.set_margin_start(4)
            titlebar.append(d)
        title_lbl = Gtk.Label(label="TERMINAL")
        title_lbl.add_css_class("terminal-title"); title_lbl.set_hexpand(True)
        title_lbl.set_halign(Gtk.Align.CENTER)
        clear_btn = Gtk.Button(label="clear")
        clear_btn.add_css_class("term-clear-btn"); clear_btn.set_valign(Gtk.Align.CENTER)
        clear_btn.connect("clicked", self._clear_terminal)
        self._term_toggle_btn = Gtk.Button(label="▾ hide")
        self._term_toggle_btn.add_css_class("term-toggle-btn"); self._term_toggle_btn.set_valign(Gtk.Align.CENTER)
        self._term_toggle_btn.set_tooltip_text("Hide/show terminal")
        self._term_toggle_btn.connect("clicked", self._on_toggle_terminal)
        titlebar.append(title_lbl); titlebar.append(clear_btn); titlebar.append(self._term_toggle_btn)
        # Collapsible body (revealer = smooth slide animation on hide/show)
        self._term_revealer = Gtk.Revealer()
        self._term_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self._term_revealer.set_transition_duration(260)
        self._term_revealer.set_reveal_child(True)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.set_size_request(-1, 112)   # compact shared panel: leaves room for the page content

        # Output panel
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        panel.add_css_class("terminal-panel"); panel.set_vexpand(True)
        out_scroll = Gtk.ScrolledWindow()
        out_scroll.set_vexpand(True)
        out_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.term_view = Gtk.TextView()
        self.term_view.set_editable(False); self.term_view.set_cursor_visible(False)
        self.term_view.set_wrap_mode(Gtk.WrapMode.CHAR)
        self.term_view.add_css_class("terminal-view")
        self.term_view.set_left_margin(8); self.term_view.set_right_margin(8)
        self.term_view.set_top_margin(8); self.term_view.set_bottom_margin(4)
        self.term_buf = self.term_view.get_buffer()
        out_scroll.set_child(self.term_view)
        panel.append(out_scroll)

        # Color tags
        for name, color, weight in [
            ("stdout",   "#b0b5bc", 400),
            ("stderr",   "#c65d5d", 400),
            ("ok",       "#7fb069", 700),
            ("err",      "#c65d5d", 700),
            ("info",     "#5eb3c7", 700),
            ("prompt",   "#e8a54b", 700),
            ("cmd_echo", "#e8a54b", 400),
            ("dim",      "#7d848c", 400),
        ]:
            self.term_buf.create_tag(name, foreground=color, weight=weight)

        # Input row
        input_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        input_row.add_css_class("terminal-input-row")
        prompt_lbl = Gtk.Label(label="$"); prompt_lbl.add_css_class("terminal-prompt-label")
        self.term_input = Gtk.Entry()
        self.term_input.add_css_class("terminal-input"); self.term_input.set_hexpand(True)
        self.term_input.set_placeholder_text("Enter command…")
        self.term_input.connect("activate", self._on_term_enter)
        input_row.append(prompt_lbl); input_row.append(self.term_input)
        panel.append(input_row)
        body.append(panel)

        self._term_revealer.set_child(body)
        wrapper.append(titlebar)
        wrapper.append(self._term_revealer)

        self._term_scroll = out_scroll
        self._term_write(f"NEXIS v{NEXIS_APP_VERSION} — authenticate sudo, then use the cards.\n", "info")
        self._term_write("$ ", "prompt")
        return wrapper

    def _on_toggle_terminal(self, _btn):
        self._terminal_visible = not self._terminal_visible
        self._term_revealer.set_reveal_child(self._terminal_visible)
        self._term_toggle_btn.set_label("▾ hide" if self._terminal_visible else "▸ show")
        self._terminal_wrapper.set_visible(self._terminal_visible)
        self._terminal_fab.set_visible(not self._terminal_visible)


    # ─── Terminal helpers ─────────────────────────────────────────────────────
    def _setup_sudo_askpass(self):
        """Create a private askpass helper so commands can request a GUI password."""
        try:
            cache_dir = os.path.dirname(self._sudo_askpass_path)
            os.makedirs(cache_dir, mode=0o700, exist_ok=True)
            helper = (
                "#!/usr/bin/env python3\n"
                "import json, os, socket, sys, uuid\n"
                "s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)\n"
                "s.settimeout(35)\n"
                "s.connect(os.environ['NEXIS_SUDO_ASKPASS_SOCKET'])\n"
                "request_id = uuid.uuid4().hex\n"
                "prompt = (sys.argv[1] if len(sys.argv) > 1 else 'Password required')\n"
                "prompt = prompt.encode('utf-8', 'replace')[:2048].decode('utf-8', 'ignore')\n"
                "s.sendall((json.dumps({'id': request_id, 'prompt': prompt, 'ppid': os.getppid()}, ensure_ascii=False) + '\\n').encode('utf-8'))\n"
                "data = bytearray()\n"
                "while b'\\n' not in data and len(data) <= 8192:\n"
                "    part = s.recv(min(1024, 8193 - len(data)))\n"
                "    if not part: raise SystemExit(1)\n"
                "    data.extend(part)\n"
                "if len(data) > 8192 or b'\\n' not in data: raise SystemExit(1)\n"
                "response = json.loads(bytes(data).split(b'\\n', 1)[0])\n"
                "if response.get('id') != request_id or response.get('status') != 'ok': raise SystemExit(1)\n"
                "password = response.get('password')\n"
                "if not isinstance(password, str) or len(password) > 4096: raise SystemExit(1)\n"
                "sys.stdout.write(password + '\\n')\n"
                "s.close()\n"
            )
            fd = os.open(self._sudo_askpass_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o700)
            with os.fdopen(fd, "w", encoding="utf-8") as helper_file:
                helper_file.write(helper)
            listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                os.unlink(self._sudo_askpass_socket)
            except FileNotFoundError:
                pass
            listener.bind(self._sudo_askpass_socket)
            os.chmod(self._sudo_askpass_socket, 0o600)
            listener.listen(4)
            listener.settimeout(1)
            self._sudo_askpass_listener = listener
            os.environ["SUDO_ASKPASS"] = self._sudo_askpass_path
            os.environ["NEXIS_SUDO_ASKPASS_SOCKET"] = self._sudo_askpass_socket
            threading.Thread(target=self._sudo_askpass_server, daemon=True).start()
        except Exception as exc:
            self._term_write(f"Could not enable sudo password popups: {exc}\n", "err") if hasattr(self, "term_buf") else None

    def _sudo_askpass_server(self):
        while not self._sudo_askpass_stopped.is_set():
            try:
                conn, _ = self._sudo_askpass_listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with conn:
                try:
                    conn.settimeout(35)
                    request_data = self._recv_askpass_frame(conn, 4096)
                    request = json.loads(request_data.decode("utf-8"))
                    if not isinstance(request, dict):
                        raise ValueError("invalid askpass request")
                    request_id = request.get("id")
                    prompt = request.get("prompt")
                    if (not isinstance(request_id, str)
                            or not re.fullmatch(r"[0-9a-f]{32}", request_id)
                            or not isinstance(prompt, str) or len(prompt) > 2048):
                        raise ValueError("invalid askpass request")
                    ppid = request.get("ppid")
                    auto_password = self._askpass_auto_answer(ppid if isinstance(ppid, int) else None)
                    if auto_password is not None:
                        conn.sendall(json.dumps(
                            {"id": request_id, "status": "ok", "password": auto_password},
                            separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n")
                        continue
                    answer = {"id": request_id, "status": "cancel", "password": "",
                              "finished": False, "lock": threading.Lock()}
                    ready = threading.Event()
                    self._sudo_askpass_active_request_id = request_id
                    GLib.idle_add(self._present_sudo_askpass_dialog,
                                  prompt, answer, ready, request_id)
                    deadline = time.monotonic() + 30
                    timed_out = False
                    disconnected = False
                    while not ready.is_set():
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            timed_out = True
                            break
                        if ready.wait(min(0.2, remaining)):
                            break
                        readable, _, _ = select.select([conn], [], [], 0)
                        if readable:
                            # The request frame was already consumed. Any
                            # readability now means disconnect or protocol
                            # data that is invalid while the prompt is pending.
                            disconnected = True
                            break
                    if timed_out:
                        with answer["lock"]:
                            if not answer["finished"]:
                                answer["finished"] = True
                                answer["status"] = "timeout"
                        GLib.idle_add(self._expire_sudo_askpass_dialog, request_id)
                    elif disconnected:
                        with answer["lock"]:
                            if not answer["finished"]:
                                answer["finished"] = True
                                answer["status"] = "error"
                        GLib.idle_add(self._expire_sudo_askpass_dialog, request_id)
                    with answer["lock"]:
                        response_data = {key: answer[key]
                                         for key in ("id", "status", "password")}
                    response = json.dumps(response_data, separators=(",", ":"),
                                          ensure_ascii=False).encode("utf-8") + b"\n"
                    if len(response) > 8192:
                        response = json.dumps({"id": request_id, "status": "error",
                                               "password": ""}).encode() + b"\n"
                    conn.sendall(response)
                except (OSError, ValueError, UnicodeError, json.JSONDecodeError,
                        ConnectionError):
                    pass

    # ── sudo session password (answers sudo's per-step prompts) ───────────────────
    _SUDO_IDLE_SECONDS = 30 * 60

    def _store_sudo_secret(self, password):
        with self._sudo_secret_lock:
            self._wipe_sudo_secret_locked()
            self._sudo_secret = bytearray(password.encode("utf-8"))
            self._sudo_last_auto = None
            self._sudo_secret_used = time.monotonic()
        if not self._sudo_idle_timer:
            self._sudo_idle_timer = GLib.timeout_add_seconds(60, self._sudo_idle_check)

    def _wipe_sudo_secret_locked(self):
        if self._sudo_secret is not None:
            for index in range(len(self._sudo_secret)):
                self._sudo_secret[index] = 0
        self._sudo_secret = None
        self._sudo_last_auto = None

    def _wipe_sudo_secret(self):
        with self._sudo_secret_lock:
            self._wipe_sudo_secret_locked()

    def _askpass_auto_answer(self, ppid):
        """The session password for a sudo prompt, or None to show the popup.

        Called from the askpass server thread. If the same sudo process asks again
        right after being answered, sudo rejected the password: forget it, send the
        bar back to its unlocked state and let the popup handle this request.
        """
        with self._sudo_secret_lock:
            if self._sudo_secret is None:
                return None
            now = time.monotonic()
            last = self._sudo_last_auto
            rejected = (ppid is not None and last is not None
                        and last[0] == ppid and now - last[1] < 15)
            if not rejected:
                self._sudo_last_auto = (ppid, now)
                self._sudo_secret_used = now
                return self._sudo_secret.decode("utf-8")
            self._wipe_sudo_secret_locked()
        GLib.idle_add(self._sudo_secret_rejected)
        return None

    def _sudo_secret_rejected(self):
        self._reset_sudo_bar("Password was not accepted — enter it again.")
        return GLib.SOURCE_REMOVE

    def _sudo_idle_check(self):
        with self._sudo_secret_lock:
            has_secret = self._sudo_secret is not None
            idle = time.monotonic() - self._sudo_secret_used
        if not has_secret:
            self._sudo_idle_timer = 0
            return GLib.SOURCE_REMOVE
        if idle >= self._SUDO_IDLE_SECONDS and not self._running:
            self._sudo_idle_timer = 0
            self._reset_sudo_bar("Locked after 30 minutes of inactivity — enter your password again.")
            return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE

    @staticmethod
    def _recv_askpass_frame(conn, max_bytes):
        data = bytearray()
        while len(data) <= max_bytes:
            chunk = conn.recv(min(1024, max_bytes + 1 - len(data)))
            if not chunk:
                raise ConnectionError("askpass client disconnected")
            data.extend(chunk)
            newline = data.find(b"\n")
            if newline >= 0:
                if newline != len(data) - 1:
                    raise ValueError("unexpected data after askpass frame")
                return bytes(data[:newline])
        raise ValueError("askpass frame exceeds size limit")

    def _present_sudo_askpass_dialog(self, prompt, answer, ready, request_id):
        if self._sudo_askpass_stopped.is_set():
            ready.set()
            return False
        if self._sudo_askpass_dialog is not None:
            # NEXIS runs one terminal task at a time; refuse overlapping asks safely.
            ready.set()
            return False
        dialog = Adw.Window(transient_for=self, modal=True, title="Sudo password needed")
        self._prepare_popup_window(dialog)
        dialog.set_default_size(420, -1)
        dialog.set_decorated(False)
        dialog.set_resizable(False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(22); box.set_margin_bottom(22)
        box.set_margin_start(22); box.set_margin_end(22)
        title = Gtk.Label(label="Sudo needs your password for this step")
        title.add_css_class("heading")
        title.set_selectable(True)
        title.set_wrap(True)
        title.set_xalign(0)
        detail = Gtk.Label(
            label="This step needs your sudo password. Enter it once in the "
                  "password bar at the top and NEXIS reuses it for every later step "
                  "(for example Update All), so you are not asked each time.\n\n"
                  "Entering it here only covers this one step.\n\n"
                  f"{prompt or 'Sudo authentication is required.'}"
        )
        detail.set_wrap(True)
        detail.set_xalign(0)
        detail.set_selectable(True)
        entry = Gtk.Entry()
        entry.set_visibility(False)
        entry.set_placeholder_text("sudo password")
        entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        entry.set_input_hints(Gtk.InputHints.NO_SPELLCHECK | Gtk.InputHints.PRIVATE)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.set_halign(Gtk.Align.END)
        cancel = Gtk.Button(label="Cancel")
        submit = Gtk.Button(label="Continue")
        submit.add_css_class("suggested-action")
        row.append(cancel); row.append(submit)
        box.append(title); box.append(detail); box.append(entry); box.append(row)
        dialog.set_content(box)
        self._sudo_askpass_dialog = dialog

        def finish(status, value=""):
            with answer["lock"]:
                if answer.get("finished"):
                    return
                answer["finished"] = True
                answer["status"] = status
                answer["password"] = value.encode("utf-8", "replace")[:4096].decode(
                    "utf-8", "ignore")
            self._sudo_askpass_dialog = None
            self._sudo_askpass_active_request_id = None
            dialog.close()
            ready.set()

        def resume_with_password(*_):
            password = entry.get_text()
            if not password:
                return
            # sudo validates this password for the blocked command itself.
            # Avoid a parallel `sudo -v` here: it can contend with the live
            # sudo process waiting on this askpass response.
            finish("ok", password)

        submit.connect("clicked", resume_with_password)
        entry.connect("activate", resume_with_password)
        cancel.connect("clicked", lambda *_: finish("cancel"))
        dialog.connect("close-request", lambda *_: (finish("cancel"), False)[1]
                       if self._sudo_askpass_dialog is dialog else False)
        self._make_popup_text_selectable(box)
        dialog.present()
        GLib.timeout_add(120, self._clear_popup_text_selection, box)
        entry.grab_focus()
        return False

    def _expire_sudo_askpass_dialog(self, request_id):
        if self._sudo_askpass_active_request_id == request_id:
            self._sudo_askpass_active_request_id = None
            if self._sudo_askpass_dialog is not None:
                self._sudo_askpass_dialog.close()
                self._sudo_askpass_dialog = None
        return False

    def _cleanup_sudo_session(self):
        """Stop askpass and revoke this app's sudo timestamp when NEXIS exits."""
        if self._sudo_askpass_stopped.is_set():
            return
        self._sudo_askpass_stopped.set()
        self._wipe_sudo_secret()
        if self._sudo_askpass_dialog is not None:
            self._sudo_askpass_dialog.close()
            self._sudo_askpass_dialog = None
        if self._sudo_askpass_listener is not None:
            try:
                self._sudo_askpass_listener.close()
            except OSError:
                pass
        for path in (self._sudo_askpass_socket, self._sudo_askpass_path):
            try:
                os.unlink(path)
            except OSError:
                pass
        try:
            subprocess.run(["sudo", "-k"], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=3)
        except Exception:
            pass

    def _defer_until_ready(self, fn):
        """Run fn on the main loop once the window has finished building.

        Builders used to schedule these with GLib.idle_add directly, which is
        only safe while construction is one uninterrupted block. Now the
        loading screen keeps the main loop turning during construction, so
        anything that touches other pages must wait until everything exists.
        """
        if getattr(self, "_booting", False):
            self._boot_deferred.append(fn)
        else:
            GLib.idle_add(fn)

    def _boot_step(self, text, fraction):
        splash = getattr(self, "_boot_splash", None)
        if splash is not None:
            try:
                splash.step(text, fraction)
            except Exception:
                self._boot_splash = None

    def _focus_global_search(self):
        if self._tab_row_widget.get_sensitive():
            self._gsearch_entry.grab_focus()
            self._gsearch_entry.select_region(0, -1)

    def _install_shortcuts(self):
        """Ctrl+K / Ctrl+F: search • Ctrl+1 … Ctrl+0: pages • Ctrl+T: terminal."""
        controller = Gtk.ShortcutController()
        controller.set_scope(Gtk.ShortcutScope.GLOBAL)

        def add(accelerator, action):
            trigger = Gtk.ShortcutTrigger.parse_string(accelerator)
            controller.add_shortcut(Gtk.Shortcut.new(
                trigger, Gtk.CallbackAction.new(lambda _w, _a, fn=action: (fn(), True)[1])))

        add("<Control>k", self._focus_global_search)
        add("<Control>f", self._focus_global_search)
        add("<Control>t", lambda: self._on_toggle_terminal(None))
        for number, page_id in enumerate(self._PAGE_ORDER, start=1):
            add(f"<Control>{number % 10}",
                lambda pid=page_id: self._switch_tab(pid)
                if self._tab_row_widget.get_sensitive() else None)
        self.add_controller(controller)

    def _on_close_request(self, *_):
        active = self._operation_manager.active_operations()
        with self._worker_lock:
            workers = tuple(self._worker_threads)
        if active or workers:
            if active:
                summary = "; ".join(
                    f"{item['operation_type']} ({item['state']})" for item in active)
                self._term_write(
                    "NEXIS is still working: " + summary +
                    ". Wait for these operations to finish before closing; package and "
                    "Recovery transactions are not force-stopped.\n", "err")
            else:
                self._term_write(
                    f"NEXIS still has {len(workers)} background worker(s); wait before closing.\n",
                    "err")
            return True
        self._shutting_down = True
        self._cleanup_sudo_session()
        return False

    def _term_write(self, text, tag="stdout"):
        end = self.term_buf.get_end_iter()
        self.term_buf.insert_with_tags_by_name(end, text, tag)
        GLib.idle_add(self._scroll_term)

    def _scroll_term(self):
        if not hasattr(self, "_term_scroll"):
            return False        # terminal not built yet (still starting up)
        adj = self._term_scroll.get_vadjustment()
        adj.set_value(adj.get_upper() - adj.get_page_size())

    def _clear_terminal(self, _=None):
        self.term_buf.set_text("")
        self._term_write("Terminal cleared.\n", "dim")
        self._term_write("$ ", "prompt")

    @staticmethod
    def _terminal_destructive_warning(cmd):
        """Advisory detector for common destructive shell commands; never a security boundary."""
        patterns = (
            (r"\brm\b[^\n;&|]*(?:\s-[^\s;&|]*[rR][^\s;&|]*\b|\s--recursive\b)[^\n;&|]*", "recursive file removal"),
            (r"\bdd\b[^\n;&|]*\bof\s*=\s*/dev/", "raw write to a device"),
            (r"\bmkfs(?:\.[\w+-]+)?\b", "filesystem creation or formatting"),
            (r"\b(?:wipefs|blkdiscard|sgdisk|gdisk|cfdisk|fdisk)\b|\bnvme\s+format\b", "partition or disk metadata change"),
            (r"\bparted\b[^\n;&|]*\b(?:mklabel|mkpart|rm|name|resizepart)\b", "partition table change"),
            (r"\bcryptsetup\b[^\n;&|]*\b(?:luksFormat|luksErase|erase|reencrypt)\b", "LUKS data or metadata destruction"),
            (r"\bfind\b[^\n;&|]*\s-delete\b", "find deletion action"),
            (r"\bbtrfs\s+subvolume\s+delete\b", "Btrfs subvolume deletion"),
            (r"\b(?:zpool\s+destroy|lvremove|vgremove|pvremove|mdadm\s+--zero-superblock)\b", "storage pool or volume removal"),
            (r"\b(?:pacman|yay)\b[^\n;&|]*(?:\s-R(?:[a-zA-Z]*)\b|\s--remove\b)", "package removal"),
            (r"\b(?:pacman|yay)\b[^\n;&|]*(?:\s-Sc(?:c)?\b|\s--clean\b)", "package cache deletion"),
            (r"\bshred\b|\btruncate\b[^\n;&|]*(?:\s-s\s*0\b|--size(?:=|\s+)0\b)", "file data destruction"),
            (r"\b(?:poweroff|reboot|shutdown)\b", "system shutdown or restart"),
        )
        found = []
        for pattern, label in patterns:
            if re.search(pattern, cmd, re.IGNORECASE):
                found.append(label)
        return list(dict.fromkeys(found))

    def _confirm_managed_action(self, action_id, targets, on_confirm, on_cancel=None):
        """Show Nexis-managed destructive action details and require explicit confirmation."""
        descriptor = self.MANAGED_DESTRUCTIVE_ACTIONS.get(action_id)
        if descriptor is None or not targets:
            self._term_write("Refusing managed destructive action: missing action or target list.\n", "err")
            return
        title, explanation, confirm_label = descriptor
        target_text = "\n".join(f"  • {target}" for target in targets)
        dialog = Adw.AlertDialog.new(title, "")
        dialog.set_extra_child(self._selectable_popup_text(
            f"{explanation}\n\nExact target(s):\n{target_text}"))
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("confirm", confirm_label)
        dialog.set_response_appearance("confirm", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")
        def on_response(_dlg, response):
            if response == "confirm":
                on_confirm()
            elif on_cancel:
                on_cancel()
        dialog.connect("response", on_response)
        self._present_modal_popup(dialog)

    def _on_term_enter(self, entry):
        cmd = entry.get_text().strip(); entry.set_text("")
        if not cmd: return
        if self._running:
            self._term_write("[busy — wait for current task]\n", "err"); return
        # This is an advisory for common command shapes, not a shell sandbox:
        # aliases, scripts, substitutions, and unrecognized tools can evade it.
        warnings = self._terminal_destructive_warning(cmd)
        if warnings:
            dialog = Adw.AlertDialog.new("Potentially destructive command", "")
            dialog.set_extra_child(self._selectable_popup_text(
                "This warning detects common patterns only and cannot identify every destructive action. "
                "Review the full command and its target before continuing.\n\n"
                f"Detected: {', '.join(warnings)}\n\nCommand:\n{cmd}"))
            dialog.add_response("cancel", "Cancel")
            dialog.add_response("run", "Run command")
            dialog.set_response_appearance("run", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_default_response("cancel")
            dialog.set_close_response("cancel")
            dialog.connect("response", self._on_terminal_command_confirmed, cmd)
            self._present_modal_popup(dialog)
            return
        self._run_terminal_input_command(cmd)

    def _on_terminal_command_confirmed(self, _dialog, response, cmd):
        if response == "run" and not self._running:
            self._run_terminal_input_command(cmd)

    def _run_terminal_input_command(self, cmd):
        """Send user-entered shell text only through the interactive shell path."""
        self._term_write(f"{cmd}\n", "cmd_echo")
        self._run_interactive_shell(cmd)

    @staticmethod
    def _widget_is_live(widget):
        return widget is not None and widget.get_root() is not None

    @staticmethod
    def _validated_package_targets(packages):
        if isinstance(packages, str):
            packages = [packages]
        if (not isinstance(packages, (list, tuple)) or not packages
                or any(not isinstance(package, str) or package.startswith("-")
                       or not re.fullmatch(r"[A-Za-z0-9@._+:-]+", package)
                       for package in packages)):
            return None
        return list(dict.fromkeys(packages))

    @staticmethod
    def _validated_app_package_targets(app):
        """Validate the primary and optional package IDs of a GUI catalog item."""
        if not isinstance(app, dict):
            return None
        extras = app.get("extra_pkgs", [])
        if not isinstance(extras, (list, tuple)):
            return None
        return NEXISWindow._validated_package_targets([app.get("pkg"), *extras])

    @staticmethod
    def _yay_noninteractive_argv(arguments):
        """Apply the same Yay prompt settings the interactive path supplies."""
        args = list(arguments)
        skip_values = False
        passthrough = []
        managed_values = {
            "--noconfirm", "--cleanmenu=false", "--diffmenu=false",
            "--editmenu=false", "--answerclean=None", "--answerdiff=None",
            "--answeredit=None",
        }
        for argument in args:
            if skip_values:
                skip_values = False
                continue
            if argument == "--sudoflags":
                skip_values = True
                continue
            if argument in managed_values:
                continue
            passthrough.append(argument)
        return [
            "yay", "--noconfirm", "--sudoflags", "-A", "--cleanmenu=false",
            "--diffmenu=false", "--editmenu=false", "--answerclean=None",
            "--answerdiff=None", "--answeredit=None", *passthrough,
        ]

    # ─── Separate command execution interfaces ───────────────────────────────
    def _start_tracked_worker(self, target, args=(), name=None):
        """Start a daemon worker while retaining it for lifecycle inspection."""
        holder = {}

        def run():
            try:
                target(*args)
            finally:
                with self._worker_lock:
                    self._worker_threads.discard(holder["thread"])

        worker = threading.Thread(target=run, name=name, daemon=True)
        holder["thread"] = worker
        with self._worker_lock:
            if self._shutting_down:
                raise RuntimeError("application is shutting down")
            self._worker_threads.add(worker)
        worker.start()
        return worker

    def _track_pty_fd(self, fd):
        with self._pty_lock:
            self._active_pty_fds.add(fd)

    def _close_tracked_pty_fd(self, fd):
        if fd is None:
            return
        with self._pty_lock:
            self._active_pty_fds.discard(fd)
        try:
            os.close(fd)
        except OSError:
            pass

    def _run_in_terminal(self, cmd, on_done=None):
        """Compatibility dispatcher: arrays use CommandRunner, strings are shell text."""
        if isinstance(cmd, (list, tuple)):
            return self._run_internal_command(cmd, on_done=on_done)
        return self._run_interactive_shell(cmd, on_done=on_done)

    def _run_internal_command_sequence(
            self, commands, on_done=None, *, cwd=None,
            continue_on_failure_indices=()):
        """Run a sequence of argv commands, stopping at the first failure."""
        if (not isinstance(commands, (list, tuple))
                or any(not isinstance(command, (list, tuple)) or not command
                       for command in commands)):
            self._term_write("[internal command sequence rejected: expected argument arrays]\n", "err")
            if on_done:
                on_done(False)
            return

        commands = [list(command) for command in commands]
        continue_on_failure_indices = frozenset(continue_on_failure_indices)

        def run_next(index):
            if index >= len(commands):
                if on_done:
                    on_done(True)
                return
            argv = commands[index]
            self._term_write(f"$ {shlex.join(argv)}\n", "cmd_echo")

            def command_done(success):
                if success:
                    run_next(index + 1)
                elif index in continue_on_failure_indices:
                    run_next(index + 1)
                elif on_done:
                    on_done(False)

            self._run_internal_command(argv, on_done=command_done, cwd=cwd)

        run_next(0)

    def _run_internal_command_fallback(self, commands, on_done=None):
        """Try argv commands in order; stop on the first successful command."""
        if (not isinstance(commands, (list, tuple))
                or any(not isinstance(command, (list, tuple)) or not command
                       for command in commands)):
            self._term_write("[internal command fallback rejected: expected argument arrays]\n", "err")
            if on_done:
                on_done(False)
            return

        commands = [list(command) for command in commands]

        def try_next(index):
            if index >= len(commands):
                if on_done:
                    on_done(False)
                return
            argv = commands[index]
            self._term_write(f"$ {shlex.join(argv)}\n", "cmd_echo")

            def command_done(success):
                if success:
                    if on_done:
                        on_done(True)
                else:
                    try_next(index + 1)

            self._run_internal_command(argv, on_done=command_done)

        try_next(0)

    def _run_interactive_shell(self, cmd, on_done=None):
        """Run user-controlled shell text in the interactive Terminal PTY."""
        if not isinstance(cmd, str):
            raise TypeError("Interactive shell commands must be strings")
        operation_id = self._operation_manager.start("interactive_shell")
        if operation_id is None:
            self._term_write("[busy — another conflicting operation is active]\n", "err")
            if on_done:
                on_done(False)
            return
        self._active_operation_id = operation_id
        history_command = cmd
        self._running = True
        self.term_input.set_sensitive(False)

        # NEXIS package operations should not stop at yay's clean/diff/edit
        # menus. Explicit targets plus these defaults keep package actions
        # noninteractive; --noconfirm also answers pacman's transaction prompt.
        cmd = (
            'sudo() { command sudo -A "$@"; }\n'
            'yay() { command yay --noconfirm --sudoflags "-A" --cleanmenu=false '
            '--diffmenu=false --editmenu=false --answerclean=None '
            '--answerdiff=None --answeredit=None "$@"; }\n' + cmd
        )

        def worker():
            success = False
            master_fd = slave_fd = None
            proc = None
            try:
                master_fd, slave_fd = pty.openpty()
                self._track_pty_fd(master_fd)
                self._track_pty_fd(slave_fd)
                ws = struct.pack("HHHH", 40, 120, 0, 0)
                fcntl.ioctl(slave_fd, termios.TIOCSWINSZ, ws)
                env = os.environ.copy()
                env.update({"TERM": "xterm-256color", "COLUMNS": "120", "LINES": "40"})
                env["SUDO_ASKPASS"] = self._sudo_askpass_path
                env["NEXIS_SUDO_ASKPASS_SOCKET"] = self._sudo_askpass_socket
                proc = subprocess.Popen(
                    cmd, shell=True,
                    stdin=slave_fd, stdout=slave_fd, stderr=slave_fd,
                    close_fds=True, env=env, start_new_session=True,
                )
                self._close_tracked_pty_fd(slave_fd)
                slave_fd = None
                self._active_proc = proc
                self._operation_manager.attach_process(operation_id, proc)
                for chunk in _pty_output_chunks(master_fd, proc):
                    # Stream output immediately so prompts without a trailing
                    # newline remain visible and can be answered.
                    text = _strip_ansi(chunk.decode("utf-8", errors="replace"))
                    if text:
                        GLib.idle_add(self._term_write, text, "stdout")
                proc.wait()
                success = proc.returncode == 0
            except Exception as exc:
                _terminate_process_group(proc)
                GLib.idle_add(self._term_write, f"[error: {exc}]\n", "err")
            finally:
                self._active_proc = None
                self._close_tracked_pty_fd(slave_fd)
                self._close_tracked_pty_fd(master_fd)
                GLib.idle_add(
                    self._cmd_finished, success, on_done, history_command, operation_id
                )

        self._start_tracked_worker(worker, name="nexis-interactive-command")

    # Arch package that provides a command (shown when a command is not installed).
    _COMMAND_PACKAGES = {
        "nmcli": "networkmanager", "xrandr": "xorg-xrandr", "lspci": "pciutils",
        "lsusb": "usbutils", "bluetoothctl": "bluez-utils", "rfkill": "util-linux",
        "findmnt": "util-linux", "lsblk": "util-linux", "dmesg": "util-linux",
        "systemctl": "systemd", "journalctl": "systemd", "timedatectl": "systemd",
        "hostnamectl": "systemd", "localectl": "systemd", "bootctl": "systemd",
        "udevadm": "systemd", "mkinitcpio": "mkinitcpio", "grub-mkconfig": "grub",
        "efibootmgr": "efibootmgr", "modprobe": "kmod", "lsmod": "kmod",
        "picom": "picom", "tlp": "tlp", "sensors": "lm_sensors",
        "pactl": "libpulse", "wpctl": "wireplumber", "git": "git",
        "makepkg": "base-devel", "flatpak": "flatpak", "ip": "iproute2",
        "timeshift": "timeshift", "auto-cpufreq": "auto-cpufreq (AUR)",
        "pacman": "pacman (Arch-based systems only)", "yay": "yay (AUR helper)",
        "sudo": "sudo", "python3": "python",
    }

    @staticmethod
    def _program_of(args):
        """The program a command will actually run (skipping sudo / env wrappers)."""
        i = 0
        if args and args[0] == "sudo":
            i = 1
            while i < len(args) and args[i].startswith("-"):
                i += 2 if args[i] in ("-u", "-g", "-p", "-C", "-D", "-h", "-r", "-t", "-T", "-U") else 1
        if i < len(args) and args[i] == "env":
            i += 1
            while i < len(args) and ("=" in args[i] or args[i].startswith("-")):
                i += 1
        return args[i] if i < len(args) else None

    def _missing_program_message(self, args):
        """None if the command can run, else a friendly 'install X' explanation."""
        wanted = ["sudo"] if args and args[0] == "sudo" else []
        wanted.append(self._program_of(args))
        for program in wanted:
            if not program:
                continue
            found = (os.access(program, os.X_OK) if os.path.isabs(program)
                     else shutil.which(program) is not None)
            if found:
                continue
            base = os.path.basename(program)
            package = self._COMMAND_PACKAGES.get(base)
            text = f"[Can't run this: '{base}' is not installed on this computer.]\n"
            if package and self._pacman_available:
                text += (f"Install it with:  sudo pacman -S {package.split(' ')[0]}\n"
                         if "(" not in package else f"It comes from: {package}\n")
            elif package:
                text += f"Install the package that provides it (on Arch it is called: {package}).\n"
            else:
                text += "Install the package that provides it with your package manager, then try again.\n"
            return text
        return None

    def _run_internal_command(self, argv, on_done=None, *, cwd=None, env_overrides=None):
        """Run an internal Nexis command with argument-array semantics and no shell."""
        if (not isinstance(argv, (list, tuple)) or not argv
                or any(not isinstance(arg, str) or "\x00" in arg for arg in argv)):
            self._term_write("[internal command rejected: expected a non-empty argument array]\n", "err")
            if on_done:
                on_done(False)
            return
        args = list(argv)
        if args[0] == "sudo" and "-A" not in args[1:3]:
            args.insert(1, "-A")
        if cwd is not None and (not isinstance(cwd, str) or not os.path.isabs(cwd)
                                or not os.path.isdir(cwd)):
            self._term_write("[internal command rejected: invalid working directory]\n", "err")
            if on_done:
                on_done(False)
            return
        if env_overrides is not None and (
                not isinstance(env_overrides, dict)
                or any(not isinstance(k, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k)
                       or not isinstance(v, str) or "\x00" in v
                       for k, v in env_overrides.items())):
            self._term_write("[internal command rejected: invalid environment overrides]\n", "err")
            if on_done:
                on_done(False)
            return
        missing = self._missing_program_message(args)
        if missing:
            self._term_write(missing, "err")
            self._term_write("$ ", "prompt")
            if on_done:
                on_done(False)
            return
        history_command = shlex.join(args)
        if self._running:
            self._term_write("[busy — wait for current task]\n", "err")
            if on_done:
                on_done(False)
            return
        operation_type = "command"
        if os.path.basename(args[0]) in ("pacman", "yay"):
            operation_type = ("package_transaction" if any(
                option in args[1:] for option in ("-S", "-R", "-U", "-Syu", "-Sy"))
                else "package_query")
        operation_id = self._operation_manager.start(operation_type)
        if operation_id is None:
            self._term_write("[busy — another conflicting operation is active]\n", "err")
            if on_done:
                on_done(False)
            return
        self._active_operation_id = operation_id
        self._running = True
        self.term_input.set_sensitive(False)

        def worker():
            success = False
            master_fd = slave_fd = None
            proc = None
            try:
                master_fd, slave_fd = pty.openpty()
                self._track_pty_fd(master_fd)
                self._track_pty_fd(slave_fd)
                ws = struct.pack("HHHH", 40, 120, 0, 0)
                fcntl.ioctl(slave_fd, termios.TIOCSWINSZ, ws)
                env = os.environ.copy()
                env.update({"TERM": "xterm-256color", "COLUMNS": "120", "LINES": "40",
                            "SUDO_ASKPASS": self._sudo_askpass_path,
                            "NEXIS_SUDO_ASKPASS_SOCKET": self._sudo_askpass_socket})
                env.update(env_overrides or {})
                proc = subprocess.Popen(
                    args, shell=False, cwd=cwd, stdin=slave_fd, stdout=slave_fd,
                    stderr=slave_fd, close_fds=True, env=env, start_new_session=True,
                )
                self._close_tracked_pty_fd(slave_fd); slave_fd = None
                self._active_proc = proc
                self._operation_manager.attach_process(operation_id, proc)
                for chunk in _pty_output_chunks(master_fd, proc):
                    output = _strip_ansi(chunk.decode("utf-8", errors="replace"))
                    if output:
                        GLib.idle_add(self._term_write, output, "stdout")
                proc.wait()
                success = proc.returncode == 0
            except Exception as exc:
                _terminate_process_group(proc)
                GLib.idle_add(self._term_write, f"[internal command error: {exc}]\n", "err")
            finally:
                self._active_proc = None
                for fd in (slave_fd, master_fd):
                    self._close_tracked_pty_fd(fd)
                GLib.idle_add(self._cmd_finished, success, on_done, history_command,
                              operation_id)

        self._start_tracked_worker(worker, name="nexis-internal-command")

    def _cmd_finished(self, success, on_done, history_command="", operation_id=None):
        if operation_id is None:
            operation_id = self._active_operation_id
        self._operation_manager.finish(operation_id, success)
        if self._active_operation_id == operation_id:
            self._active_operation_id = None
        self._running = False
        self._term_write("[done]\n" if success else "[failed]\n",
                         "ok" if success else "err")
        self._term_write("$ ", "prompt")
        self.term_input.set_sensitive(True)
        self.term_input.grab_focus()
        # ── system notification ──
        try:
            icon = "dialog-information" if success else "dialog-error"
            msg  = "Task completed successfully." if success else "Task finished with errors."
            subprocess.Popen(
                ["notify-send", "-i", icon, "NEXIS", msg],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass
        # Record each successful command before its callback can start the
        # next command in a chained operation.
        self._log_command_history(history_command, success)
        if on_done:
            on_done(success)

    def _log_command_history(self, command, success):
        detail = " ".join((command or "").split())
        if not detail:
            return
        lower = detail.lower()
        action = "system"
        name = "Command completed"
        if "yay -s" in lower or "pacman -s" in lower:
            action, name = "install", "Package installation or update"
        elif "pacman -r" in lower:
            action, name = "remove", "Package removal"
        elif "systemctl start" in lower:
            name = "Service started"
        elif "systemctl stop" in lower:
            name = "Service stopped"
        elif "timeshift --create" in lower:
            action, name = "backup", "Timeshift snapshot created"
        self._log_history(action, name, detail,
                          status="Succeeded" if success else "Failed")

    # ─── sudo auth ────────────────────────────────────────────────────────────
    def _on_sudo_submit(self, _):
        password = self._sudo_entry.get_text()
        if not password:
            self._sudo_status.set_label("Enter your password first.")
            self._sudo_status.remove_css_class("sudo-label-ok")
            self._sudo_status.add_css_class("sudo-label-err")
            return
        self._sudo_status.set_label("Authenticating…")
        self._sudo_status.remove_css_class("sudo-label-ok")
        self._sudo_status.remove_css_class("sudo-label-err")
        self._sudo_status.add_css_class("sudo-label")
        self.set_focus(None)
        self._sudo_entry.set_sensitive(False)
        self._sudo_auth_btn.set_sensitive(False)
        self._sudo_spinner.set_visible(True)
        self._sudo_spinner.start()
        threading.Thread(target=self._sudo_auth_thread, args=(password,), daemon=True).start()

    @staticmethod
    def _verify_sudo_password(password, timeout=15):
        """Validate sudo on a controlling PTY in an isolated helper process."""
        import sys
        helper = (
            "import os,pty,select,signal,sys,termios,time\n"
            "password=sys.stdin.buffer.readline(8193)\n"
            "if len(password)>8192: raise SystemExit(2)\n"
            "if password.endswith(b'\\n'): password=password[:-1]\n"
            "prompt=b'NEXIS_SUDO_AUTH_PROMPT:'\n"
            "env=os.environ.copy(); env.pop('SUDO_ASKPASS',None); env.pop('NEXIS_SUDO_ASKPASS_SOCKET',None)\n"
            "pid,fd=pty.fork()\n"
            "if pid==0:\n"
            " try:\n"
            "  attrs=termios.tcgetattr(0); attrs[3]&=~termios.ECHO; termios.tcsetattr(0,termios.TCSANOW,attrs)\n"
            "  os.execvpe('sudo',['sudo','-S','-p',prompt.decode('ascii'),'-v'],env)\n"
            " except Exception: os._exit(127)\n"
            "def stop():\n"
            " # sudo runs setuid-root, so kill() from the user may be refused (EPERM).\n"
            " # Hanging up the pty always reaches it; never block on waitpid.\n"
            " try: os.close(fd)\n"
            " except OSError: pass\n"
            " for sig in (signal.SIGTERM,signal.SIGKILL):\n"
            "  try: os.kill(pid,sig)\n"
            "  except OSError: pass\n"
            "  for _ in range(40):\n"
            "   try: w,_s=os.waitpid(pid,os.WNOHANG)\n"
            "   except ChildProcessError: return\n"
            "   if w==pid: return\n"
            "   time.sleep(0.05)\n"
            "deadline=time.monotonic()+16; transcript=bytearray(); sent=0; status=None\n"
            "while status is None:\n"
            " remaining=deadline-time.monotonic()\n"
            " if remaining<=0:\n"
            "  stop()\n"
            "  print('FAIL\\nsudo authentication timed out'); raise SystemExit(0)\n"
            " readable,_,_=select.select([fd],[],[],min(0.15,remaining))\n"
            " if readable:\n"
            "  try: chunk=os.read(fd,4096)\n"
            "  except OSError: chunk=b''\n"
            "  if chunk:\n"
            "   transcript.extend(chunk)\n"
            "   count=transcript.count(prompt)\n"
            "   if sent<1 and count>=1: os.write(fd,password+b'\\n'); sent=1\n"
            "   elif sent>=1 and count>=2:\n"
            "    stop()\n"
            "    print('FAIL\\nIncorrect password'); raise SystemExit(0)\n"
            "  else: time.sleep(0.02)\n"
            " waited,raw=os.waitpid(pid,os.WNOHANG)\n"
            " if waited==pid: status=raw\n"
            "code=os.waitstatus_to_exitcode(status)\n"
            "detail=transcript.replace(prompt,b'').decode('utf-8','replace').strip()\n"
            "print(('OK' if code==0 else 'FAIL')+'\\n'+detail)\n"
        )
        env = os.environ.copy()
        env.pop("SUDO_ASKPASS", None)
        env.pop("NEXIS_SUDO_ASKPASS_SOCKET", None)
        try:
            result = subprocess.run(
                [sys.executable, "-c", helper], input=password + "\n",
                capture_output=True, text=True, timeout=timeout + 5, env=env)
        except subprocess.TimeoutExpired:
            return False, "sudo authentication timed out"
        except OSError as exc:
            return False, str(exc)
        lines = result.stdout.splitlines()
        if result.returncode == 0 and lines and lines[0] == "OK":
            return True, ""
        detail = " ".join(("\n".join(lines[1:]) or result.stderr).split())
        return False, detail or f"sudo authentication helper exited with status {result.returncode}"

    def _sudo_auth_thread(self, password):
        ok, detail = self._verify_sudo_password(password)
        # Verification itself never exposes the password (sudo's no-echo input only).
        # On success it is handed back so later sudo steps need no popup; it is kept
        # in memory only (see _store_sudo_secret) and never in an environment variable.
        GLib.idle_add(self._apply_sudo_result, ok, detail, password if ok else None)

    def _apply_sudo_result(self, ok, detail="", password=None):
        self._sudo_spinner.stop()
        self._sudo_spinner.set_visible(False)
        self._sudo_entry.set_text("")
        self._sudo_entry.set_visibility(False)
        # Re-enable on failure; successful authentication locks both controls below.
        self._sudo_entry.set_sensitive(True)
        self._sudo_auth_btn.set_sensitive(True)

        if ok:
            self._sudo_fail_count = 0
            self.sudo_ok = True
            if password:
                self._store_sudo_secret(password)
            # Clean up any old askpass file if it exists
            try:
                if os.path.exists(self._askpass_path):
                    open(self._askpass_path, "w").close()
                    os.remove(self._askpass_path)
            except Exception:
                pass

            self._sudo_bar_box.remove_css_class("sudo-bar")
            self._sudo_bar_box.add_css_class("sudo-bar-authed")
            self._sudo_status.remove_css_class("sudo-label-err")
            self._sudo_status.remove_css_class("sudo-label")
            self._sudo_status.add_css_class("sudo-label-ok")
            self._sudo_status.set_label("✔  Authenticated")
            self._term_write("Root access granted for this NEXIS session.\n", "ok")
            self._term_write("$ ", "prompt")
            self._ever_authed = True
            self._show_sudo_warning(False)
            self._dismiss_sudo_overlay()
            # Lock the main auth controls after success. Later sudo steps are answered
            # with the session password; if sudo ever rejects it, the bar unlocks again.
            self._sudo_entry.set_sensitive(False)
            self._sudo_auth_btn.set_sensitive(False)
        else:
            self.sudo_ok = False
            self._sudo_status.remove_css_class("sudo-label-ok")
            self._sudo_status.remove_css_class("sudo-label")
            self._sudo_status.add_css_class("sudo-label-err")
            short_detail = " ".join((detail or "").split())[:180]
            self._sudo_status.set_label(
                "✖  Authentication failed" +
                (f": {short_detail}" if short_detail else " — try again"))
            self._sudo_entry.set_sensitive(True)
            self._sudo_entry.grab_focus()
            self._term_write(
                "Authentication failed" + (f": {short_detail}" if short_detail else ".") + "\n",
                "err")
            self._term_write("$ ", "prompt")
            self._sudo_fail_count = getattr(self, "_sudo_fail_count", 0) + 1
            if self._sudo_fail_count >= 2:
                user = os.environ.get("USER", "your-user")
                self._term_write(
                    "Tip: click the eye icon in the password box to check what you typed "
                    "(keyboard layout / Caps Lock). Repeated wrong passwords can "
                    f"temporarily lock the account; reset it with: su -c 'faillock --user {user} --reset'\n",
                    "dim")
                self._term_write("$ ", "prompt")
        self._refresh_package_action_sensitivity()

    def _reset_sudo_bar(self, message="Authentication needed — enter your password again."):
        """Unlock the main sudo bar so the user can authenticate again.

        After a successful login the bar locks itself. If the app later
        decides the session is no longer valid (sudo_ok -> False), the bar
        must be reopened, otherwise there is no way to re-authenticate.
        """
        self.sudo_ok = False
        self._wipe_sudo_secret()
        self._sudo_bar_box.remove_css_class("sudo-bar-authed")
        self._sudo_bar_box.add_css_class("sudo-bar")
        self._sudo_entry.set_text("")
        self._sudo_entry.set_sensitive(True)
        self._sudo_auth_btn.set_sensitive(True)
        self._sudo_status.remove_css_class("sudo-label-ok")
        self._sudo_status.remove_css_class("sudo-label-err")
        self._sudo_status.add_css_class("sudo-label")
        self._sudo_status.set_label(message)
        self._refresh_package_action_sensitivity()
        GLib.idle_add(lambda: (self._sudo_entry.grab_focus(), False)[1])

    # ─── yay check ────────────────────────────────────────────────────────────
    def _auto_check(self):
        self._check_yay()
        return False

    def _check_yay(self, show_popup=False):
        self.yay_badge.set_label("Checking yay…")
        self.yay_badge.remove_css_class("badge-ok")
        self.yay_badge.remove_css_class("badge-fail")
        self.yay_badge.add_css_class("badge-checking")
        threading.Thread(
            target=self._check_yay_thread, args=(show_popup,), daemon=True
        ).start()

    def _check_yay_thread(self, show_popup=False):
        yay_path = shutil.which("yay")
        found = yay_path is not None
        version = ""
        if found:
            try:
                result = subprocess.run(
                    [yay_path, "--version"], capture_output=True, text=True,
                    timeout=5, check=False,
                )
                version = (result.stdout or result.stderr).strip().splitlines()[0]
            except (OSError, subprocess.SubprocessError, IndexError):
                version = "Version unavailable"
        GLib.idle_add(self._apply_yay_result, found, version, show_popup)

    def _apply_yay_result(self, found, version="", show_popup=False):
        self.yay_ok = found
        self.yay_badge.remove_css_class("badge-checking")
        if found:
            # ── yay found: unlock entire UI ──────────────────────────────────
            self._limited_mode = False
            self._unlock_ui()
            self.yay_badge.set_label("  yay: ready")
            self.yay_badge.add_css_class("badge-ok")
            if show_popup:
                self._show_yay_found_popup(version)
            self._yay_banner.set_visible(False)
            self._term_write("yay found — checking installed packages…\n", "ok")
            self._check_installed_apps()
            # unlock install buttons
            for pkg, btn in self._app_btns.items():
                if btn.get_label() not in ("Installed", "Retry"):
                    btn.set_sensitive(True)
            if hasattr(self, "_win_btns"):
                for pkg, btn in self._win_btns.items():
                    if btn.get_label() not in ("Installed", "Retry"):
                        btn.set_sensitive(True)
            if hasattr(self, "_gaming_batch_btn"):
                self._gaming_batch_btn.set_sensitive(True)
            if hasattr(self, "_tools_batch_btn"):
                self._tools_batch_btn.set_sensitive(True)
        else:
            # ── yay missing: lock the UI behind the explanation screen, unless the
            #    user already chose to continue in limited mode ───────────────────
            if not self._limited_mode:
                self._lock_ui()
            self.yay_badge.set_label("  yay: missing" if self._pacman_available else "  no pacman")
            self.yay_badge.add_css_class("badge-fail")
            self._yay_banner.set_visible(self._pacman_available)
            self._term_write(
                "yay not found — install it from the top-right banner.\n" if self._pacman_available
                else "pacman not found — package features are unavailable on this system.\n", "err")
            for btn in self._app_btns.values():
                btn.set_sensitive(False)
        self._refresh_package_action_sensitivity()
        self._term_write("$ ", "prompt")

    def _show_yay_found_popup(self, version):
        dlg = Adw.AlertDialog.new("yay is installed", "")
        details = f"yay was found on your system.\n\nVersion: {version or 'Version unavailable'}"
        dlg.set_extra_child(self._selectable_popup_text(details))
        dlg.add_response("close", "Close")
        dlg.set_default_response("close")
        dlg.set_close_response("close")
        self._present_modal_popup(dlg)

    # ─── Check which apps are already installed ───────────────────────────────
    def _check_installed_apps(self):
        threading.Thread(target=self._check_installed_thread, daemon=True).start()

    def _check_installed_thread(self):
        operation_id = self._operation_manager.start("package_status_check", read_only=True)
        if operation_id is None:
            return
        results = {}
        try:
            all_pkgs = self._validated_package_targets(
                [a.get("pkg") for a in APPS + GAMING_APPS + TOOLS + WINDOWS_APPS]) or []
            for pkg in all_pkgs:
                try:
                    r = subprocess.run(
                        ["pacman", "-Q", pkg], capture_output=True, text=True,
                        timeout=5)
                    results[pkg] = r.returncode == 0
                except (subprocess.TimeoutExpired, OSError):
                    # A damaged package database must not leave the status worker
                    # blocked forever. Treat an indeterminate package as absent.
                    results[pkg] = False
        finally:
            self._operation_manager.finish(operation_id, True)
        GLib.idle_add(self._apply_installed_results, results)

    def _apply_installed_results(self, results):
        for pkg, installed in results.items():
            btn = self._app_btns.get(pkg) or self._win_btns.get(pkg)
            if not btn or btn.get_root() is None: continue
            if installed:
                btn.set_label("Installed")
                for cls in ("btn-install", "btn-error", "btn-installing"):
                    btn.remove_css_class(cls)
                btn.add_css_class("btn-done")
                btn.set_sensitive(False)
                rbtn = self._app_reinstall_btns.get(pkg)
                if rbtn: rbtn.set_visible(True)
                ubtn = self._app_uninstall_btns.get(pkg)
                if ubtn: ubtn.set_visible(True)
        self._refresh_package_action_sensitivity()
        self._term_write("Package status check complete.\n", "dim")

    # ─── Install yay ──────────────────────────────────────────────────────────
    def _on_install_yay(self, btn):
        if not self._require_sudo(): return
        if self._running:
            self._term_write("[busy] wait for current task.\n", "err"); return
        if os.geteuid() == 0:
            self._term_write(
                "Install yay from a regular user session; makepkg must not run as root.\n",
                "err")
            return
        btn.set_label("Installing…"); btn.set_sensitive(False)
        self._yay_spinner.set_visible(True)
        self._yay_spinner.start()
        self._term_write("\n--- Installing yay ---\n", "info")
        self._run_internal_command(
            ["sudo", "-A", "pacman", "-S", "--needed", "--noconfirm",
             "git", "base-devel"],
            on_done=lambda ok: self._yay_bootstrap_dependencies_done(ok, btn))

    def _yay_bootstrap_dependencies_done(self, success, btn):
        if not success:
            self._finish_yay_bootstrap(False, btn, "Could not install yay build dependencies.")
            return
        import tempfile
        try:
            build_dir = tempfile.mkdtemp(prefix="nexis-yay-build-")
            os.chmod(build_dir, 0o700)
            info = os.lstat(build_dir)
            expected_parent = os.path.realpath(tempfile.gettempdir())
            if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                    or info.st_uid != os.getuid()
                    or os.path.dirname(os.path.realpath(build_dir)) != expected_parent):
                raise RuntimeError("temporary build directory failed ownership checks")
        except (OSError, RuntimeError) as exc:
            self._finish_yay_bootstrap(False, btn, f"Could not create a safe build directory: {exc}")
            return

        checkout = os.path.join(build_dir, "checkout")
        clone_argv = ["git", "clone", "--", "https://aur.archlinux.org/yay.git", checkout]
        self._run_internal_command(
            clone_argv,
            on_done=lambda ok: self._yay_bootstrap_clone_done(ok, btn, build_dir, checkout))

    def _yay_bootstrap_clone_done(self, success, btn, build_dir, checkout):
        if not success:
            self._finish_yay_bootstrap(
                False, btn, "Could not clone the yay build repository.", build_dir)
            return
        threading.Thread(
            target=self._validate_yay_checkout_thread,
            args=(btn, build_dir, checkout), daemon=True).start()

    def _validate_yay_checkout_thread(self, btn, build_dir, checkout):
        error = ""
        try:
            checkout_info = os.lstat(checkout)
            git_dir = os.path.join(checkout, ".git")
            git_info = os.lstat(git_dir)
            remote = subprocess.run(
                ["git", "config", "--get", "remote.origin.url"], cwd=checkout,
                capture_output=True, text=True, timeout=10, check=False)
            if (not stat.S_ISDIR(checkout_info.st_mode) or stat.S_ISLNK(checkout_info.st_mode)
                    or checkout_info.st_uid != os.getuid()
                    or not stat.S_ISDIR(git_info.st_mode) or stat.S_ISLNK(git_info.st_mode)
                    or git_info.st_uid != os.getuid()
                    or remote.returncode != 0
                    or remote.stdout.strip().rstrip("/") not in (
                        "https://aur.archlinux.org/yay.git",
                        "https://aur.archlinux.org/yay")):
                raise RuntimeError("cloned repository identity or ownership did not validate")
        except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
            error = str(exc)
        GLib.idle_add(self._yay_bootstrap_checkout_validated, btn, build_dir, checkout, error)

    def _yay_bootstrap_checkout_validated(self, btn, build_dir, checkout, error):
        if error:
            self._finish_yay_bootstrap(
                False, btn, f"Yay checkout validation failed: {error}", build_dir)
            return False
        self._run_internal_command(
            ["makepkg", "-si", "--noconfirm", "--needed"], cwd=checkout,
            on_done=lambda ok: self._finish_yay_bootstrap(
                ok, btn, "" if ok else "makepkg failed while building or installing yay.", build_dir))
        return False

    def _finish_yay_bootstrap(self, success, btn, message="", build_dir=None):
        cleanup_error = ""
        if build_dir:
            try:
                import tempfile
                info = os.lstat(build_dir)
                if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                        or info.st_uid != os.getuid()
                        or not os.path.basename(build_dir).startswith("nexis-yay-build-")
                        or os.path.dirname(os.path.realpath(build_dir))
                        != os.path.realpath(tempfile.gettempdir())):
                    raise RuntimeError("refusing to remove a build directory outside this transaction")
                shutil.rmtree(build_dir)
            except (OSError, RuntimeError) as exc:
                cleanup_error = str(exc)
        self._yay_spinner.stop()
        self._yay_spinner.set_visible(False)
        if success and not cleanup_error:
            self._term_write("yay installation complete!\n", "ok")
            self._check_yay()
            return
        if cleanup_error:
            message = (message + " " if message else "") + f"Build directory cleanup failed: {cleanup_error}"
        self._term_write(message or "Yay installation did not complete.\n", "err")
        btn.set_label("Install yay"); btn.set_sensitive(True)

    # ─── Install single app ───────────────────────────────────────────────────
    def _on_install(self, app, btn, reinstall=False):
        if not self._require_sudo(): return
        if not self.yay_ok:
            self._term_write("Install yay first!\n", "err"); return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        package_targets = self._validated_app_package_targets(app)
        if package_targets is None:
            self._term_write("Invalid package identifier; install was not started.\n", "err")
            return

        rbtn = self._app_reinstall_btns.get(app["pkg"])
        ubtn = self._app_uninstall_btns.get(app["pkg"])

        btn.set_label("…")
        for cls in ("btn-install", "btn-error", "btn-done"):
            btn.remove_css_class(cls)
        btn.add_css_class("btn-installing"); btn.set_sensitive(False)
        if rbtn:
            rbtn.set_sensitive(False)
        if ubtn:
            ubtn.set_sensitive(False)

        cmd = self._yay_noninteractive_argv(["-S", *package_targets])
        label = f"Reinstalling {app['name']}" if reinstall else f"Installing {app['name']}"
        self._term_write(f"\n--- {label} ---\n", "info")
        self._term_write(f"$ {shlex.join(cmd)}\n", "cmd_echo")

        def done(ok):
            if ok:
                btn.set_label("Installed")
                btn.remove_css_class("btn-installing")
                btn.add_css_class("btn-done"); btn.set_sensitive(False)
                if rbtn:
                    rbtn.set_visible(True); rbtn.set_sensitive(True)
                if ubtn:
                    ubtn.set_visible(True); ubtn.set_sensitive(True)
            else:
                btn.set_label("Retry")
                btn.remove_css_class("btn-installing")
                btn.add_css_class("btn-error"); btn.set_sensitive(True)
                if rbtn:
                    rbtn.set_sensitive(True)
                if ubtn:
                    ubtn.set_sensitive(True)

        self._run_internal_command(cmd, on_done=done)

    # ─── Uninstall single app ─────────────────────────────────────────────────
    def _on_uninstall_clicked(self, app, btn):
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return

        # If sudo is not authenticated, show the same overlay used for installs
        # and bail — user must authenticate first via the sudo bar above.
        if not self.sudo_ok:
            self._show_sudo_required_overlay()
            return

        # Sudo session is active — proceed directly to scan + confirm dialog.
        threading.Thread(target=self._scan_user_dirs_thread, args=(app, btn), daemon=True).start()

    def _scan_user_dirs_thread(self, app, btn):
        pkg = app["pkg"]
        candidates = [
            os.path.expanduser(f"~/.config/{pkg}"),
            os.path.expanduser(f"~/.cache/{pkg}"),
            os.path.expanduser(f"~/.local/share/{pkg}"),
        ]
        found = [p for p in candidates if os.path.exists(p)]
        GLib.idle_add(self._show_uninstall_dialog, app, btn, found)

    def _show_uninstall_dialog(self, app, btn, user_dirs):
        body = (f"This will remove the “{app['name']}” package.\n"
                f"Exact package target: {app['pkg']}")

        dlg = Adw.AlertDialog.new(f"Uninstall {app['name']}?", "")

        # Deleting the package and deleting personal data are two separate
        # decisions — uninstalling an app should not silently wipe configs,
        # save files, or caches the user may want to keep for a reinstall
        # later. Default is OFF (keep data), so data loss always requires
        # an explicit, separate opt-in rather than being bundled into the
        # single "Uninstall" confirmation.
        delete_data_check = None
        extra = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        extra.append(self._selectable_popup_text(body))
        if user_dirs:
            folder_lbl = Gtk.Label(
                label="These personal data folders were found:")
            folder_lbl.set_halign(Gtk.Align.START)
            folder_lbl.add_css_class("dim-label")
            folder_lbl.set_selectable(True)
            extra.append(folder_lbl)

            paths_lbl = Gtk.Label(
                label="\n".join(f"  •  {p}" for p in user_dirs))
            paths_lbl.set_halign(Gtk.Align.START)
            paths_lbl.set_wrap(True)
            paths_lbl.set_selectable(True)
            extra.append(paths_lbl)

            delete_data_check = Gtk.CheckButton(
                label="Also delete these folders (cannot be undone)")
            delete_data_check.set_active(False)
            delete_data_check.set_margin_top(6)
            extra.append(delete_data_check)

        dlg.set_extra_child(extra)

        dlg.add_response("cancel", "Cancel")
        dlg.add_response("uninstall", "Uninstall")
        dlg.set_response_appearance("uninstall", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_default_response("cancel")
        dlg.set_close_response("cancel")
        dlg.connect("response", self._on_uninstall_dialog_response,
                   app, btn, user_dirs, delete_data_check)
        self._present_modal_popup(dlg)

    def _on_uninstall_dialog_response(self, dlg, response, app, btn,
                                      user_dirs, delete_data_check):
        if response != "uninstall":
            return
        # Only pass along dirs to delete if the checkbox exists AND is
        # checked — unchecked or absent both mean "keep the user's data".
        dirs_to_delete = (
            user_dirs if (delete_data_check and delete_data_check.get_active())
            else []
        )
        self._do_uninstall(app, btn, dirs_to_delete)

    def _do_uninstall(self, app, btn, user_dirs):
        package_targets = self._validated_app_package_targets(app)
        if package_targets is None:
            self._term_write("Invalid package identifier; uninstall was not started.\n", "err")
            return
        rbtn = self._app_reinstall_btns.get(app["pkg"])
        ubtn = self._app_uninstall_btns.get(app["pkg"])

        btn.set_label("…")
        for cls in ("btn-install", "btn-error", "btn-done"):
            btn.remove_css_class(cls)
        btn.add_css_class("btn-installing"); btn.set_sensitive(False)
        if rbtn:
            rbtn.set_visible(False); rbtn.set_sensitive(False)
        if ubtn:
            ubtn.set_sensitive(False)

        cmd = ["sudo", "-A", "pacman", "-Rns", "--noconfirm", "--", *package_targets]
        self._term_write(f"\n--- Uninstalling {app['name']} ---\n", "info")
        self._term_write(f"$ {shlex.join(cmd)}\n", "cmd_echo")

        def done(ok):
            if ok:
                # user_dirs here only contains paths the user explicitly
                # opted to delete via the checkbox — see
                # _on_uninstall_dialog_response. An empty list (unchecked,
                # or no checkbox shown) means nothing is touched below.
                for p in user_dirs:
                    try:
                        # Refuse to follow symlinks when deleting — a
                        # malicious or stray symlink inside a config dir
                        # pointing outside it should never cause us to
                        # delete something outside the expected app path.
                        if os.path.islink(p):
                            os.unlink(p)
                        elif os.path.isdir(p):
                            shutil.rmtree(p)
                        else:
                            os.remove(p)
                        self._term_write(f"Removed {p}\n", "dim")
                    except Exception as exc:
                        self._term_write(f"Could not remove {p}: {exc}\n", "err")
                btn.set_label("Install")
                btn.remove_css_class("btn-installing")
                btn.add_css_class("btn-install"); btn.set_sensitive(True)
                if ubtn:
                    ubtn.set_visible(False)
                self._term_write(f"{app['name']} uninstalled.\n", "ok")
            else:
                btn.set_label("Installed")
                btn.remove_css_class("btn-installing")
                btn.add_css_class("btn-done"); btn.set_sensitive(False)
                if rbtn:
                    rbtn.set_visible(True); rbtn.set_sensitive(True)
                if ubtn:
                    ubtn.set_sensitive(True)

        self._run_internal_command(cmd, on_done=done)
    def _batch_install(self, app_list):
        if not self._require_sudo(): return
        if not self.yay_ok:
            self._term_write("Install yay first!\n", "err"); return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return

        # Only install apps that aren't already done
        pending = [
            a for a in app_list
            if self._widget_is_live(self._app_btns.get(a["pkg"])) and
               self._app_btns[a["pkg"]].get_label() not in ("Installed",)
        ]
        if not pending:
            self._term_write("All apps already installed!\n", "ok"); return

        self._term_write(f"\n--- Batch install: {len(pending)} apps ---\n", "info")
        total = len(pending)

        # Show the big download banner under the header
        self._show_download_banner(f"Installing {total} apps…", determinate=True, total=total)

        def install_next(index):
            if index >= len(pending):
                self._term_write("✅ Batch install complete!\n", "ok")
                self._finish_download_banner(success=True)
                return

            app = pending[index]
            package_targets = self._validated_app_package_targets(app)
            if package_targets is None:
                self._term_write("Invalid package identifier; batch install stopped.\n", "err")
                self._finish_download_banner(success=False)
                return
            btn = self._app_btns.get(app["pkg"])
            if self._widget_is_live(btn):
                btn.set_label("…")
                for cls in ("btn-install", "btn-error"):
                    btn.remove_css_class(cls)
                btn.add_css_class("btn-installing")
                btn.set_sensitive(False)

            cmd = self._yay_noninteractive_argv(["-S", *package_targets])
            self._term_write(f"\n[{index+1}/{total}] Installing {app['name']}…\n", "info")
            self._term_write(f"$ {shlex.join(cmd)}\n", "cmd_echo")
            self._download_title.set_label(f"Installing {app['name']}…")

            def done(ok):
                self._update_download_progress(index + 1, total)
                if self._widget_is_live(btn):
                    if ok:
                        btn.set_label("Installed")
                        btn.remove_css_class("btn-installing")
                        btn.add_css_class("btn-done"); btn.set_sensitive(False)
                        self._push_undo(
                            f"Installed {app['name']}",
                            ["sudo", "-A", "pacman", "-Rns", "--noconfirm",
                             "--", *package_targets])
                    else:
                        btn.set_label("Retry")
                        btn.remove_css_class("btn-installing")
                        btn.add_css_class("btn-error"); btn.set_sensitive(True)
                elif ok:
                    # The card may have been rebuilt while the package was
                    # installing, but the package operation is still undoable.
                    self._push_undo(
                        f"Installed {app['name']}",
                        ["sudo", "-A", "pacman", "-Rns", "--noconfirm",
                         "--", *package_targets])
                install_next(index + 1)

            self._run_internal_command(cmd, on_done=done)

        install_next(0)

    # ─── Quick fix ────────────────────────────────────────────────────────────
    # =========================================================================
    # v9.0 — Undo / Restore bar
    # =========================================================================
    def _build_undo_bar(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        bar.add_css_class("undo-bar")
        bar.set_visible(False)

        self._undo_label = Gtk.Label(label="")
        self._undo_label.add_css_class("undo-label")
        self._undo_label.set_hexpand(True)
        self._undo_label.set_halign(Gtk.Align.START)

        undo_btn = Gtk.Button(label="↩  Undo")
        undo_btn.add_css_class("undo-btn")
        undo_btn.connect("clicked", self._on_undo)
        self._gate_sudo_button(undo_btn)

        dismiss_btn = Gtk.Button(label="✕")
        dismiss_btn.add_css_class("term-clear-btn")
        dismiss_btn.connect("clicked", lambda _: self._undo_bar.set_visible(False))

        bar.append(self._undo_label)
        bar.append(undo_btn)
        bar.append(dismiss_btn)
        return bar

    def _push_undo(self, description: str, undo_cmd):
        """Register an undoable operation and show the undo bar."""
        if (not isinstance(undo_cmd, (list, tuple)) or not undo_cmd
                or any(not isinstance(arg, str) or "\x00" in arg for arg in undo_cmd)):
            self._term_write("Cannot register an unsafe undo operation.\n", "err")
            return
        self._undo_stack.append({"desc": description, "cmd": undo_cmd})
        self._undo_label.set_label(f"Last action: {description}")
        self._undo_bar.set_visible(True)

    def _on_undo(self, _):
        if not self._require_sudo(): return
        if not self._undo_stack:
            self._undo_bar.set_visible(False)
            return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err")
            return
        op = self._undo_stack.pop()
        self._undo_bar.set_visible(bool(self._undo_stack))
        if self._undo_stack:
            self._undo_label.set_label(f"Last action: {self._undo_stack[-1]['desc']}")
        self._term_write(f"\n--- Undoing: {op['desc']} ---\n", "info")
        undo_cmd = op["cmd"]
        if not isinstance(undo_cmd, (list, tuple)):
            self._term_write(
                "This undo entry is invalid and will not be executed.\n", "err")
            return
        self._term_write(f"$ {shlex.join(undo_cmd)}\n", "cmd_echo")
        self._run_internal_command(undo_cmd)

    # =========================================================================
    # v9.0 — Task manager bar (bottom)
    # =========================================================================
    def _build_task_bar(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        bar.add_css_class("task-bar")
        bar.set_visible(False)

        self._task_label = Gtk.Label(label="")
        self._task_label.add_css_class("task-label")
        self._task_label.set_hexpand(True)
        self._task_label.set_halign(Gtk.Align.START)

        self._task_progress = Gtk.ProgressBar()
        self._task_progress.set_pulse_step(0.06)
        self._task_progress.set_show_text(False)

        cancel_btn = Gtk.Button(label="✕  Cancel")
        cancel_btn.add_css_class("task-cancel-btn")
        cancel_btn.connect("clicked", self._on_cancel_task)

        bar.append(self._task_label)
        bar.append(self._task_progress)
        bar.append(cancel_btn)
        return bar

    def _show_task(self, label: str):
        self._task_label.set_label(label)
        self._task_bar.set_visible(True)
        self._task_cancelled = False
        # Pulse animation
        def _pulse():
            if self._running:
                self._task_progress.pulse()
                return True
            self._task_bar.set_visible(False)
            return False
        GLib.timeout_add(120, _pulse)

    def _on_cancel_task(self, _):
        self._task_cancelled = True
        operation_id = self._active_operation_id
        active = next((item for item in self._operation_manager.active_operations()
                       if item["operation_id"] == operation_id), None)
        if active is None:
            self._term_write("No cancellable child process is active.\n", "dim")
            return
        operation_type = active["operation_type"]
        if operation_type in ("package_transaction", "recovery_install"):
            self._term_write(
                f"{operation_type.replace('_', ' ').capitalize()} is in progress. "
                "Nexis will not force-stop it; wait for its transaction to finish.\n", "err")
            return
        process = active.get("active_process")
        self._operation_manager.request_cancellation(operation_id)
        if process is None:
            self._term_write("Cancellation requested; the worker is finishing its current step.\n", "info")
            return
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except (OSError, AttributeError):
            try:
                process.terminate()
            except OSError:
                pass

        def escalate():
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (OSError, AttributeError):
                    try:
                        process.kill()
                    except OSError:
                        pass

        threading.Thread(target=escalate, name="nexis-cancel-escalation", daemon=True).start()
        self._term_write("Cancellation requested for the active process group.\n", "err")
        self._task_bar.set_visible(False)

    # =========================================================================

    # ─── Update page ──────────────────────────────────────────────────────────
    def _build_update_page(self):
        left_scroll = Gtk.ScrolledWindow()
        left_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        left_scroll.set_hexpand(True)
        left_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        left_body.set_margin_top(10); left_body.set_margin_bottom(12)
        left_body.set_margin_start(22); left_body.set_margin_end(16)
        left_scroll.set_child(left_body)
        left_body.append(self._build_update_section())
        return left_scroll

    def _build_update_section(self):
        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)

        # Header row
        hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hdr_row.set_hexpand(True)
        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        titles.set_hexpand(True)
        ey = Gtk.Label(label="MAINTENANCE"); ey.add_css_class("section-eyebrow"); ey.set_halign(Gtk.Align.START)
        ti = Gtk.Label(label="Update Apps"); ti.add_css_class("section-title"); ti.set_halign(Gtk.Align.START)
        titles.append(ey); titles.append(ti)
        hdr_row.append(titles)
        self._update_all_btn = Gtk.Button(label="🔄  Update All")
        self._update_all_btn.add_css_class("btn-update-all")
        self._update_all_btn.set_sensitive(False)
        self._update_all_btn.set_valign(Gtk.Align.CENTER)
        self._update_all_btn.connect("clicked", self._on_update_all)
        hdr_row.append(self._update_all_btn)
        sec.append(hdr_row)

        # Status bar
        self._update_status_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self._update_status_bar.add_css_class("update-status-bar")
        self._update_status_lbl = Gtk.Label(label="Click 'Check for Updates' to scan installed apps.")
        self._update_status_lbl.add_css_class("update-status-lbl")
        self._update_status_lbl.set_hexpand(True); self._update_status_lbl.set_halign(Gtk.Align.START)
        check_btn = Gtk.Button(label="Check for Updates")
        check_btn.add_css_class("check-btn")
        check_btn.connect("clicked", self._on_check_updates)
        self._gate_sudo_button(check_btn)
        self._update_status_bar.append(self._update_status_lbl)
        self._update_status_bar.append(check_btn)
        sec.append(self._update_status_bar)

        # Progress bar
        self._update_progress = Gtk.ProgressBar()
        self._update_progress.add_css_class("install-progress")
        self._update_progress.set_show_text(True)
        self._update_progress.set_visible(False)
        sec.append(self._update_progress)

        # App cards grid
        self._update_btns: dict[str, Gtk.Button] = {}
        self._update_version_lbls: dict[str, Gtk.Label] = {}
        grid = Gtk.FlowBox()
        grid.set_max_children_per_line(2); grid.set_min_children_per_line(1)
        grid.set_selection_mode(Gtk.SelectionMode.NONE)
        grid.set_row_spacing(8); grid.set_column_spacing(8)
        grid.set_homogeneous(True)

        for app in APPS + GAMING_APPS:
            outer = Gtk.Box(); outer.set_hexpand(True)
            outer.set_margin_top(1); outer.set_margin_bottom(1)
            outer.set_margin_start(1); outer.set_margin_end(1)
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            card.add_css_class("update-card"); card.set_hexpand(True)

            icon_lbl = Gtk.Label(label=app["icon"])
            icon_lbl.add_css_class("app-icon-label")
            icon_lbl.set_margin_start(10); icon_lbl.set_margin_top(8); icon_lbl.set_margin_bottom(8)

            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            info.set_hexpand(True)
            name_lbl = Gtk.Label(label=app["name"]); name_lbl.add_css_class("app-name"); name_lbl.set_halign(Gtk.Align.START)
            pkg_lbl  = Gtk.Label(label=app["pkg"]);  pkg_lbl.add_css_class("app-pkg");   pkg_lbl.set_halign(Gtk.Align.START)
            ver_lbl  = Gtk.Label(label="—  not checked"); ver_lbl.add_css_class("update-version-na"); ver_lbl.set_halign(Gtk.Align.START)
            cmd_lbl  = Gtk.Label(label=app.get("update_cmd", f"yay -S {app['pkg']} --noconfirm"))
            cmd_lbl.add_css_class("app-pkg"); cmd_lbl.set_halign(Gtk.Align.START)
            info.append(name_lbl); info.append(pkg_lbl); info.append(ver_lbl); info.append(cmd_lbl)
            self._update_version_lbls[app["pkg"]] = ver_lbl

            btn = Gtk.Button(label="Update")
            btn.add_css_class("btn-update"); btn.set_sensitive(False)
            btn.set_valign(Gtk.Align.CENTER); btn.set_margin_end(10)
            btn.connect("clicked", lambda _, a=app, b=btn: self._on_update_app(a, b))
            self._update_btns[app["pkg"]] = btn

            card.append(icon_lbl); card.append(info); card.append(btn)
            outer.append(card)
            grid.append(outer)

        sec.append(grid)
        return sec

    def _on_check_updates(self, _):
        self._update_status_lbl.set_label("Checking installed versions…")
        self._update_status_lbl.remove_css_class("update-status-ok")
        self._update_status_lbl.add_css_class("update-status-lbl")
        for lbl in self._update_version_lbls.values():
            lbl.set_label("checking…"); lbl.remove_css_class("update-version"); lbl.add_css_class("update-version-na")
        threading.Thread(target=self._check_updates_thread, daemon=True).start()

    def _check_updates_thread(self):
        operation_id = self._operation_manager.start("package_version_check", read_only=True)
        if operation_id is None:
            return
        results = {}
        try:
            for app in APPS + GAMING_APPS:
                package_targets = self._validated_app_package_targets(app)
                if package_targets is None:
                    continue
                for package in package_targets:
                    r = subprocess.run(["pacman", "-Q", package],
                                       capture_output=True, text=True, timeout=5)
                    if r.returncode == 0:
                        results[package] = r.stdout.strip().split(" ", 1)[-1] or "installed"
                    else:
                        results[package] = None
        finally:
            self._operation_manager.finish(operation_id, True)
        GLib.idle_add(self._apply_update_check, results)

    def _apply_update_check(self, results):
        installed_count = sum(1 for v in results.values() if v)
        for pkg, version in results.items():
            lbl = self._update_version_lbls.get(pkg)
            btn = self._update_btns.get(pkg)
            if not lbl or not btn: continue
            if version:
                lbl.set_label(f"installed: {version}")
                lbl.remove_css_class("update-version-na"); lbl.add_css_class("update-version")
                btn.set_sensitive(self.yay_ok and self.sudo_ok)
            else:
                lbl.set_label("not installed")
                lbl.remove_css_class("update-version"); lbl.add_css_class("update-version-na")
                btn.set_sensitive(False)
        self._update_status_lbl.set_label(f"✔  {installed_count} apps installed and ready to update.")
        self._update_status_lbl.remove_css_class("update-status-lbl")
        self._update_status_lbl.add_css_class("update-status-ok")
        if installed_count > 0 and self.yay_ok and self.sudo_ok:
            self._update_all_btn.set_sensitive(True)
        self._refresh_package_action_sensitivity()

    def _on_update_app(self, app, btn):
        if not self._require_sudo(): return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        package_targets = self._validated_app_package_targets(app)
        if package_targets is None:
            self._term_write("Invalid package identifier; update was not started.\n", "err")
            return
        cmd = self._yay_noninteractive_argv(["-S", *package_targets])
        btn.set_sensitive(False); btn.set_label("…")
        self._term_write(f"\n--- Updating {app['name']} ---\n", "info")
        self._term_write(f"$ {shlex.join(cmd)}\n", "cmd_echo")
        self._switch_tab("update")
        def done(ok):
            btn.set_label("✔ Done" if ok else "Retry")
            btn.set_sensitive(not ok and self.sudo_ok and self.yay_ok)
        self._run_internal_command(cmd, on_done=done)

    def _on_update_all(self, _):
        if not self._require_sudo(): return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        pending = [
            app for app in APPS + GAMING_APPS
            if self._update_btns.get(app["pkg"]) and self._update_btns[app["pkg"]].get_sensitive()
        ]
        if not pending:
            self._term_write("No apps to update — run Check for Updates first.\n", "err"); return
        total = len(pending)
        self._update_progress.set_visible(True)
        self._update_progress.set_fraction(0.0); self._update_progress.set_text(f"0 / {total}")
        self._update_all_btn.set_sensitive(False)
        self._term_write(f"\n--- Update All: {total} apps ---\n", "info")
        self._switch_tab("update")

        def update_next(index):
            if index >= len(pending):
                self._term_write("✅ All apps updated!\n", "ok")
                self._update_progress.set_fraction(1.0); self._update_progress.set_text("Done!")
                GLib.timeout_add_seconds(3, lambda: self._update_progress.set_visible(False))
                self._update_all_btn.set_sensitive(True)
                return
            app = pending[index]
            package_targets = self._validated_app_package_targets(app)
            if package_targets is None:
                self._term_write("Invalid package identifier; update batch stopped.\n", "err")
                self._update_all_btn.set_sensitive(True)
                return
            btn = self._update_btns.get(app["pkg"])
            if btn: btn.set_label("…"); btn.set_sensitive(False)
            cmd = self._yay_noninteractive_argv(["-S", *package_targets])
            self._term_write(f"\n[{index+1}/{total}] Updating {app['name']}…\n", "info")
            self._term_write(f"$ {shlex.join(cmd)}\n", "cmd_echo")
            def done(ok):
                frac = (index + 1) / total
                self._update_progress.set_fraction(frac); self._update_progress.set_text(f"{index+1} / {total}")
                if btn: btn.set_label("✔ Done" if ok else "Retry"); btn.set_sensitive(not ok and self.sudo_ok and self.yay_ok)
                update_next(index + 1)
            self._run_internal_command(cmd, on_done=done)

        update_next(0)

    # v9.0 — Package History page
    # =========================================================================
    def _build_history_page(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.set_vexpand(True)

        # Toolbar
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        toolbar.set_margin_top(18); toolbar.set_margin_bottom(10)
        toolbar.set_margin_start(22); toolbar.set_margin_end(22)

        title = Gtk.Label(label="Operation History")
        title.add_css_class("section-title"); title.set_hexpand(True)
        title.set_halign(Gtk.Align.START)

        clear_btn = Gtk.Button(label="🗑  Clear History")
        clear_btn.add_css_class("history-clear-btn")
        clear_btn.connect("clicked", self._clear_history)
        self._gate_sudo_button(clear_btn)

        toolbar.append(title); toolbar.append(clear_btn)
        outer.append(toolbar)

        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self._history_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._history_box.set_margin_start(22); self._history_box.set_margin_end(22)
        self._history_box.set_margin_bottom(22)

        self._history_empty_lbl = Gtk.Label(label="No operations recorded yet.")
        self._history_empty_lbl.add_css_class("sudo-label")
        self._history_empty_lbl.set_valign(Gtk.Align.CENTER)
        self._history_empty_lbl.set_halign(Gtk.Align.CENTER)
        self._history_empty_lbl.set_vexpand(True)
        self._history_box.append(self._history_empty_lbl)

        scroll.set_child(self._history_box)
        outer.append(scroll)
        return outer

    def _log_history(self, action: str, name: str, detail: str = "",
                     status: str = "Succeeded"):
        import datetime
        entry = {
            "action": action,
            "name":   name,
            "detail": detail,
            "status": status,
            "time":   datetime.datetime.now().strftime("%Y-%m-%d  %H:%M:%S"),
        }
        self._history.append(entry)
        GLib.idle_add(self._add_history_card, entry)

    def _add_history_card(self, entry: dict):
        # Hide empty label
        self._history_empty_lbl.set_visible(False)

        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        card.add_css_class("history-card")

        # Action icon + colour
        icons = {"install": "📦", "remove": "🗑", "fix": "🔧",
                 "system": "🔄", "driver": "🎛", "backup": "💾"}
        css_map = {"install": "history-action-install", "remove": "history-action-remove",
                   "fix": "history-action-fix", "system": "history-action-system",
                   "driver": "history-action-install", "backup": "history-action-system"}
        icon = Gtk.Label(label=icons.get(entry["action"], "•"))
        icon.set_margin_start(12); icon.set_margin_top(10); icon.set_margin_bottom(10)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        info.set_hexpand(True)
        name_lbl = Gtk.Label(label=entry["name"])
        name_lbl.add_css_class("history-pkg"); name_lbl.set_halign(Gtk.Align.START)
        act_lbl = Gtk.Label(label=entry["action"].upper())
        act_lbl.add_css_class(css_map.get(entry["action"], "history-action-fix"))
        act_lbl.set_halign(Gtk.Align.START)
        info.append(name_lbl); info.append(act_lbl)
        status_lbl = Gtk.Label(label=entry.get("status", "Succeeded").upper())
        status_lbl.add_css_class(
            "history-status-success"
            if entry.get("status", "Succeeded") == "Succeeded"
            else "history-status-failed"
        )
        status_lbl.set_halign(Gtk.Align.START)
        info.append(status_lbl)
        if entry.get("detail"):
            detail_lbl = Gtk.Label(label=entry["detail"])
            detail_lbl.add_css_class("history-detail")
            detail_lbl.set_halign(Gtk.Align.START)
            detail_lbl.set_xalign(0)
            detail_lbl.set_wrap(True)
            info.append(detail_lbl)

        time_lbl = Gtk.Label(label=entry["time"])
        time_lbl.add_css_class("history-time")
        time_lbl.set_valign(Gtk.Align.CENTER)
        time_lbl.set_margin_end(14)

        card.append(icon); card.append(info); card.append(time_lbl)
        # Insert newest on top (after empty label)
        self._history_box.prepend(card)

    def _clear_history(self, _):
        self._history.clear()
        # Remove all cards except the empty label
        child = self._history_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            if child is not self._history_empty_lbl:
                self._history_box.remove(child)
            child = nxt
        self._history_empty_lbl.set_visible(True)

    # =========================================================================
    # Recovery System page
    # =========================================================================
    def _recovery_kernel_inventory(self, loader=None):
        """Inventory installed boot kernels and select only a uniquely evidenced default."""
        env = os.environ.copy()
        env["SUDO_ASKPASS"] = self._sudo_askpass_path
        env["NEXIS_SUDO_ASKPASS_SOCKET"] = self._sudo_askpass_socket

        def command(args, timeout=12):
            try:
                result = subprocess.run(args, capture_output=True, text=True,
                                        timeout=timeout, env=env)
                return result.returncode == 0, result.stdout.strip(), result.stderr.strip()
            except (OSError, subprocess.SubprocessError) as exc:
                return False, "", str(exc)

        def read_privileged(path):
            ok, content, _ = command(["sudo", "-A", "cat", "--", path])
            return content if ok else ""

        listed, output, error = command([
            "sudo", "-A", "find", "/boot", "-type", "f",
            "-name", "vmlinuz*", "-printf", "%p\\n"], timeout=20)
        inventory = []
        if not listed:
            return {"candidates": inventory, "selected": None,
                    "state": "UNKNOWN", "reason": error or "could not enumerate /boot kernels"}

        running_package = ""
        run_ok, running, _ = command(["uname", "-r"], timeout=5)
        if run_ok and running:
            owner_ok, owner_text, _ = command(
                ["pacman", "-Qo", f"/usr/lib/modules/{running}"], timeout=10)
            owner_match = re.search(r"is owned by\s+([^\s]+)", owner_text) if owner_ok else None
            running_package = owner_match.group(1) if owner_match else ""
        module_packages = {}
        try:
            for module_dir in Path("/usr/lib/modules").iterdir():
                pkgbase_file = module_dir / "pkgbase"
                if module_dir.is_dir() and pkgbase_file.is_file():
                    package_name = pkgbase_file.read_text(
                        encoding="utf-8", errors="replace").strip()
                    if package_name:
                        module_packages[package_name] = module_dir.name
        except OSError:
            pass
        initrd_listed, initrd_output, _ = command([
            "sudo", "-A", "find", "/boot", "-type", "f",
            "(", "-name", "initramfs", "-o", "-name", "initramfs-*", ")",
            "-printf", "%p\\n"], timeout=20)
        initramfs_candidates = ([Path(value.strip()) for value in initrd_output.splitlines()
                                 if value.strip()] if initrd_listed else [])
        for raw_path in output.splitlines():
            path = Path(raw_path.strip())
            if not (path.name == "vmlinuz" or path.name.startswith("vmlinuz-")):
                continue
            kernel_valid = command(["sudo", "-A", "test", "-s", str(path)])[0]
            flavor = (path.name.removeprefix("vmlinuz-") if path.name != "vmlinuz"
                      else path.parent.name)
            adjacent_initrds = [candidate for candidate in initramfs_candidates
                                if candidate.parent == path.parent]
            initramfs = adjacent_initrds[0] if len(adjacent_initrds) == 1 else None
            owner_ok, owner_text, _ = command(["pacman", "-Qo", str(path)], timeout=10)
            owner_match = re.search(r"is owned by\s+([^\s]+)", owner_text) if owner_ok else None
            package = owner_match.group(1) if owner_match else ""
            if not package:
                package = next((name for name in module_packages if name in path.parts), "")
            if not package and running_package and running_package in path.parts:
                package = running_package
            is_eac = "eac" in (package + " " + flavor).lower()
            inventory.append({
                "kernel": path, "package": package, "kernel_flavor": flavor,
                "kernel_release": module_packages.get(package, ""),
                "initramfs": initramfs,
                "initramfs_candidates": initramfs_candidates,
                "boot_entry": "", "default_hits": 0,
                "running": bool(package and running_package == package), "eac": is_eac,
                "default": False, "kernel_valid": kernel_valid,
            })

        def mark_default(entry_path, kernel_name, initrd_names,
                         kernel_relative=None, initrd_relatives=None):
            kernel_matches = [candidate for candidate in inventory
                              if ((kernel_relative and
                                   str(candidate["kernel"]).endswith(kernel_relative))
                                  or (not kernel_relative and
                                      candidate["kernel"].name == kernel_name))]
            if len(kernel_matches) != 1:
                return
            candidate = kernel_matches[0]
            initrd_names = {Path(name).name for name in initrd_names}
            image_matches = [path for path in candidate["initramfs_candidates"]
                             if ((initrd_relatives and any(
                                 str(path).endswith(relative)
                                 for relative in initrd_relatives))
                                 or (not initrd_relatives and path.name in initrd_names))]
            if len(image_matches) != 1:
                return
            candidate["default_hits"] += 1
            if candidate["default_hits"] == 1:
                candidate["default"] = True
                candidate["boot_entry"] = entry_path
                candidate["initramfs"] = image_matches[0]
            else:
                candidate["default"] = False

        # The configured default entry is evidence only when the active
        # loader is known. Match its exact kernel and initramfs references.
        if loader == "systemd-boot":
            entry_dirs = ("/boot/loader/entries", "/efi/loader/entries",
                          "/boot/efi/loader/entries")
            for entry_dir in entry_dirs:
                ok, names, _ = command(["sudo", "-A", "find", entry_dir,
                                        "-maxdepth", "1", "-type", "f",
                                        "-name", "*.conf", "-printf", "%p\\n"])
                if not ok:
                    continue
                loader_conf = os.path.join(os.path.dirname(entry_dir), "loader.conf")
                default_match = re.search(
                    r"(?im)^\s*default\s+([^\s#]+)", read_privileged(loader_conf))
                default_id = default_match.group(1) if default_match else ""
                entries = []
                for entry_path in names.splitlines():
                    entry_path = entry_path.strip()
                    text = read_privileged(entry_path)
                    linux_match = re.search(r"(?im)^\s*linux\s+([^\s#]+)", text)
                    if not linux_match:
                        continue
                    initrd_names = [Path(value).name for value in
                                    re.findall(r"(?im)^\s*initrd\s+([^\s#]+)", text)]
                    title_match = re.search(r"(?im)^\s*title\s+(.+?)\s*$", text)
                    entry_id = Path(entry_path).stem
                    entry_filename = Path(entry_path).name
                    title = title_match.group(1).strip() if title_match else ""
                    if not default_id or not (fnmatch.fnmatch(entry_id, default_id)
                                              or fnmatch.fnmatch(entry_filename, default_id)
                                              or fnmatch.fnmatch(title, default_id)):
                        continue
                    image_name = Path(linux_match.group(1)).name
                    entries.append((entry_path, image_name, initrd_names))
                for entry_path, image_name, initrd_names in entries:
                    mark_default(entry_path, image_name, initrd_names)

        elif loader == "limine":
            config_paths = (
                "/boot/limine.conf", "/boot/limine/limine.conf",
                "/boot/limine.cfg", "/boot/EFI/BOOT/limine.conf",
                "/efi/EFI/LIMINE/limine.conf", "/efi/EFI/limine/limine.conf",
                "/boot/efi/EFI/LIMINE/limine.conf",
                "/boot/efi/EFI/limine/limine.conf",
            )
            for config_path in config_paths:
                text = read_privileged(config_path)
                if not text:
                    continue
                entries = []
                parents = []
                current = None
                global_options = []

                def finish_limine_entry():
                    if current is not None:
                        entries.append(current)

                for line in text.splitlines():
                    stripped = line.strip()
                    if not stripped or stripped.startswith("#"):
                        continue
                    if stripped.startswith(("/", ":")):
                        finish_limine_entry()
                        if stripped.startswith(":"):
                            depth = 1
                            title = stripped[1:].strip()
                        else:
                            depth = len(stripped) - len(stripped.lstrip("/"))
                            title = stripped[depth:].strip()
                        if title.startswith("+"):
                            title = title[1:].strip()
                        if not title:
                            current = None
                            continue
                        parents = parents[:max(0, depth - 1)]
                        full_path = "/".join([*parents, title])
                        current = {"title": title, "path": full_path,
                                   "kernel": "", "initrd": ""}
                        parents.append(title)
                        continue
                    if current is None:
                        global_options.append(stripped)
                        continue
                    option = re.match(r"(?i)^(path|module_path|module)\s*:\s*(.*?)\s*$",
                                      stripped)
                    if option:
                        key, value = option.groups()
                        basename = Path(value.split("}")[-1]).name
                        reference_match = re.search(r":\s*(/[^\s]+)\s*$", value)
                        reference_path = reference_match.group(1).lstrip("/") if reference_match else ""
                        if key.lower() == "path":
                            current["kernel"] = basename
                            current["kernel_relative"] = reference_path
                        else:
                            current["initrd"] = basename
                            current["initrd_relatives"] = [reference_path]
                finish_limine_entry()

                global_text = "\n".join(global_options)
                default_match = re.search(
                    r"(?im)^\s*default_entry\s*:\s*(.+?)\s*$", global_text)
                default_value = (default_match.group(1).strip().strip("\"'")
                                 if default_match else "1")
                remember_match = re.search(
                    r"(?im)^\s*remember_last_entry\s*:\s*(yes|true)\s*$",
                    global_text)
                if remember_match:
                    # Limine may restore a previous selection instead of the
                    # configured default; that state is not available here.
                    continue
                if default_value.isdigit():
                    selected_entries = [entries[int(default_value) - 1]] \
                        if 1 <= int(default_value) <= len(entries) else []
                else:
                    selected_entries = [entry for entry in entries
                                        if entry["path"] == default_value]
                for entry in selected_entries:
                    if entry["kernel"] and entry["initrd"]:
                        mark_default(f"{config_path}#{entry['path']}",
                                     entry["kernel"], [entry["initrd"]],
                                     entry.get("kernel_relative"),
                                     entry.get("initrd_relatives"))

        elif loader == "grub":
            defaults_text = read_privileged("/etc/default/grub")
            configured_match = re.search(
                r"(?m)^\s*GRUB_DEFAULT\s*=\s*['\"]?([^'\"\n]+)", defaults_text)
            default_value = configured_match.group(1).strip() if configured_match else ""
            if default_value == "saved":
                grubenv = (read_privileged("/boot/grub/grubenv")
                           or read_privileged("/boot/grub2/grubenv"))
                saved_match = re.search(r"(?m)^saved_entry=(.+?)\s*$", grubenv)
                default_value = saved_match.group(1).strip() if saved_match else ""
            # Submenu paths require hierarchical parsing. Refuse those instead
            # of interpreting a leaf index as a top-level default.
            if default_value and ">" not in default_value:
                for config_path in ("/boot/grub/grub.cfg", "/boot/grub2/grub.cfg"):
                    text = read_privileged(config_path)
                    if not text:
                        continue
                    entries = list(re.finditer(
                        r"(?m)^\s*menuentry\s+(['\"])(.*?)\1([^\n]*)\n(.*?)(?=^\s*menuentry\s|^\s*submenu\s|\Z)",
                        text, re.DOTALL))
                    numeric_default = default_value.isdigit()
                    if numeric_default and re.search(r"(?m)^\s*submenu\s", text):
                        continue
                    for index, entry in enumerate(entries):
                        title, suffix, body = entry.group(2).strip(), entry.group(3), entry.group(4)
                        id_match = re.search(r"--id(?:=|\s+)([^\s]+)", suffix)
                        entry_id = id_match.group(1).strip("\"'") if id_match else ""
                        selected = ((numeric_default and int(default_value) == index)
                                    or (not numeric_default
                                        and default_value in (title, entry_id)))
                        if not selected:
                            continue
                        linux_match = re.search(
                            r"(?im)^\s*(?:linux|linuxefi)\s+([^\s]+)", body)
                        initrd_match = re.search(
                            r"(?im)^\s*(?:initrd|initrdefi)\s+(.+?)\s*$", body)
                        if not linux_match or not initrd_match:
                            continue
                        mark_default(
                            f"{config_path}#{entry_id or title}",
                            Path(linux_match.group(1)).name,
                            [Path(value).name for value in initrd_match.group(1).split()],
                        )

        defaults = [candidate for candidate in inventory
                    if candidate["default"] and candidate["default_hits"] == 1]
        usable = [candidate for candidate in inventory
                  if not candidate["eac"] and candidate["package"]
                  and candidate["kernel_valid"] and candidate["initramfs"]]
        selected = defaults[0] if len(defaults) == 1 and defaults[0] in usable else None
        if selected:
            state, reason = "SELECTED", "selected by the configured default boot entry"
        elif len([candidate for candidate in usable if candidate["running"]]) == 1:
            # The running kernel is direct evidence that this exact installed
            # package and its adjacent boot assets can boot. This is useful on
            # CachyOS/Limine systems where several kernels are installed but
            # their config uses UUID-relative paths that cannot be resolved
            # against the mounted /boot namespace.
            selected = next(candidate for candidate in usable if candidate["running"])
            state, reason = "SELECTED", (
                f"selected the uniquely identified currently running package "
                f"{selected['package']} and its adjacent initramfs")
        elif len(defaults) == 1 and defaults[0]["eac"]:
            state, reason = "EAC_DEFAULT", (
                f"the configured default boot entry selects EAC kernel {defaults[0]['kernel']}; "
                "Nexis will not repair it or guess another kernel")
        elif len(inventory) == 1 and len(usable) == 1:
            selected = usable[0]
            state, reason = "SELECTED", "only one non-EAC kernel with a matching initramfs is installed"
        elif inventory and all(candidate["eac"] for candidate in inventory):
            state, reason = "EAC_ONLY", "only EAC kernel candidates were found; Nexis will not select or repair them"
        elif not inventory:
            state, reason = "MISSING", "no installed /boot/vmlinuz-* kernel was found"
        else:
            state, reason = "UNRESOLVED", "multiple or incomplete kernel candidates could not be tied to one default boot entry"
        return {"candidates": inventory, "selected": selected,
                "state": state, "reason": reason}

    def _detect_recovery_bootloader(self):
        """Return a bootloader only when current firmware identifies it."""
        try:
            bootctl = subprocess.run(["bootctl", "status"], capture_output=True,
                                     text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            bootctl = subprocess.CompletedProcess([], 1, "", "")
        if (bootctl.returncode == 0 and
                "current boot loader" in bootctl.stdout.lower() and
                "systemd-boot" in bootctl.stdout.lower()):
            return "systemd-boot"
        try:
            efi_status = subprocess.run(["efibootmgr", "-v"], capture_output=True,
                                        text=True, timeout=5).stdout
            current = re.search(r"(?im)^BootCurrent:\s*([0-9a-f]+)", efi_status)
            current_line = next((line.lower() for line in efi_status.splitlines()
                                 if current and re.match(
                                     rf"(?i)^Boot{current.group(1)}\*?\s", line)), "")
        except (OSError, subprocess.TimeoutExpired):
            current_line = ""
        # BootCurrent is authoritative when firmware identifies Limine. Do not
        # require os.path.isfile here: ESPs are often mounted with permissions
        # that hide their contents from the unprivileged UI process.
        if "limine" in current_line:
            return "limine"
        if "grub" in current_line:
            return "grub"
        if any(token in current_line for token in ("systemd", "linux boot manager")):
            return "systemd-boot"
        # Residual configs do not establish which loader the firmware uses.
        # The Recovery dialog keeps explicit Limine/GRUB/systemd-boot choices
        # available when firmware evidence cannot resolve the active loader.
        return None

    def _detect_recovery_efi_mount(self):
        """Find the mounted FAT partition referenced by the active EFI entry.

        When firmware exposes the active GPT partition GUID, require an exact
        PARTUUID match. If it cannot identify the active partition, only use a
        single unambiguous FAT mount; never guess among multiple ESPs.
        """
        mounts = []
        for mount in ("/efi", "/boot/efi", "/boot"):
            if not os.path.ismount(mount):
                continue
            try:
                fs = subprocess.run(
                    ["findmnt", "-n", "-o", "FSTYPE", "--target", mount],
                    capture_output=True, text=True, timeout=5).stdout.strip().lower()
            except (OSError, subprocess.TimeoutExpired):
                continue
            if fs in {"vfat", "fat", "fat16", "fat32"}:
                mounts.append(mount)
        if not mounts:
            return None

        active_guid = ""
        try:
            result = subprocess.run(["efibootmgr", "-v"], capture_output=True,
                                    text=True, timeout=5)
            current = re.search(r"(?im)^BootCurrent:\s*([0-9a-f]+)", result.stdout)
            active_line = next((line for line in result.stdout.splitlines()
                                if current and re.match(
                                    rf"(?i)^Boot{current.group(1)}\*?\s", line)), "")
            hd = re.search(r"(?i)HD\(\d+,GPT,([0-9a-f-]+),", active_line)
            active_guid = hd.group(1).lower() if hd else ""
        except (OSError, subprocess.TimeoutExpired):
            pass
        if active_guid:
            for mount in mounts:
                try:
                    partuuid = subprocess.run(
                        ["findmnt", "-n", "-o", "PARTUUID", "--target", mount],
                        capture_output=True, text=True, timeout=5).stdout.strip().lower()
                except (OSError, subprocess.TimeoutExpired):
                    continue
                if partuuid == active_guid:
                    return mount
            return None

        try:
            result = subprocess.run(["bootctl", "--print-esp-path"],
                                    capture_output=True, text=True, timeout=5)
            esp = os.path.realpath(result.stdout.strip()) if result.returncode == 0 else ""
            for mount in mounts:
                if esp and esp == os.path.realpath(mount):
                    return mount
        except (OSError, subprocess.TimeoutExpired):
            pass
        return mounts[0] if len(mounts) == 1 else None

    def _recovery_preflight(self, on_progress=None, boot_override=None, efi_override=None):
        """Check required commands, libraries, boot files, and EFI readiness."""
        items = []
        packages = set()
        blockers = []

        def report_progress(message):
            if on_progress:
                on_progress(message)

        report_progress("Checking Python and required tools…")

        def add(title, ready, detail, package=None, blocking=False):
            state = "ready" if ready else ("blocked" if blocking or not package else "missing")
            items.append((state, title, detail))
            if ready:
                return
            if package:
                packages.add(package)
            if blocking or not package:
                blockers.append(detail)

        try:
            version_result = subprocess.run(
                ["/usr/bin/python3", "-c",
                 "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
                capture_output=True, text=True, timeout=5)
            version = tuple(int(part) for part in version_result.stdout.strip().split(".")[:2])
            python_ready = version_result.returncode == 0 and version >= (3, 11)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            version = ()
            python_ready = False
        add("Python 3.11 or newer", python_ready,
            f"System Python {'.'.join(map(str, version))} meets the Recovery minimum."
            if python_ready else
            f"Recovery needs system Python 3.11 or newer; found "
            f"{'.'.join(map(str, version)) if version else 'no usable /usr/bin/python3'}. "
            "Install the Arch package python.",
            "python")

        required_tools = [
            ("pacman", "pacman", None),
            ("python3", "python", "Runs the Recovery engine and KDE crash monitor."),
            ("systemctl", "systemd", "Runs and enables the Recovery services."),
            ("systemd-run", "systemd", "Schedules a safe return to the desktop after Recovery exits."),
            ("findmnt", "util-linux", "Finds the root, kernel, initramfs, and EFI filesystems."),
            ("lsblk", "util-linux", "Reads storage state for the Recovery checks."),
            ("mount", "util-linux", "Allows the installer to mount an existing EFI partition."),
            ("install", "coreutils", "Writes the Recovery files and systemd unit files."),
            ("cp", "coreutils", "Copies the Recovery engine to the EFI partition."),
            ("rm", "coreutils", "Replaces old Nexis Recovery files safely during reinstall."),
            ("mv", "coreutils", "Atomically replaces boot and service configuration files."),
            ("df", "coreutils", "Checks free space on the selected EFI partition."),
            ("find", "findutils", "Finds the installed kernel without relying on desktop-user EFI permissions."),
            ("mkdir", "coreutils", "Creates Recovery directories."),
            ("chown", "coreutils", "Sets safe ownership for Recovery log directories."),
            ("chmod", "coreutils", "Sets read permissions on the installed Recovery engine."),
            ("clear", "ncurses", "Prepares the text Recovery screen."),
            ("file", "file", "Checks installed kernel and initramfs files."),
            ("mkinitcpio", "mkinitcpio", "Rebuilds an initramfs when the repair plan requires it."),
            ("journalctl", "systemd", "Shows the KDE crash messages in Recovery."),
            ("loginctl", "systemd", "Identifies active KDE sessions for crash monitoring."),
            ("pgrep", "procps-ng", "Detects whether Plasma shell and KWin are still running."),
            ("getent", "glibc", "Maps the KDE session user ID to its account name."),
        ]
        for command, package, explanation in required_tools:
            ready = shutil.which(command) is not None
            if command == "pacman":
                add("pacman package manager", ready,
                    "Missing. Nexis cannot install requirements until pacman is restored manually."
                    if not ready else
                    "Available for dependency installation and confirmed repairs.",
                    blocking=not ready)
            else:
                add(f"{command} command", ready,
                    (f"Missing command. Install or repair the {package} package. {explanation}"
                     if not ready else f"Available from the {package} package."),
                    package=package)

        pydantic_ok = False
        try:
            result = subprocess.run(
                ["/usr/bin/python3", "-c",
                 "import pydantic; assert int(pydantic.__version__.split('.')[0]) >= 2"],
                capture_output=True, text=True, timeout=8)
            pydantic_ok = result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            pass
        add("Pydantic Python library (version 2+)", pydantic_ok,
            "Missing or too old. Install or repair the python-pydantic package; "
            "it supplies the data-model library used by the Recovery engine." if not pydantic_ok
            else "Available to the system Python used by Recovery.",
            package="python-pydantic")

        report_progress("Checking KDE Plasma and system services…")
        desktop_env = " ".join((os.environ.get("XDG_CURRENT_DESKTOP", ""),
                                 os.environ.get("DESKTOP_SESSION", ""))).lower()
        plasma_session = any(token in desktop_env for token in ("kde", "plasma"))
        plasma_bins = shutil.which("plasmashell") and any(
            shutil.which(name) for name in ("kwin_wayland", "kwin_x11"))
        kde_ready = bool(plasma_session and plasma_bins)
        add("KDE Plasma session", kde_ready,
            "KDE Plasma is active and the Plasma shell and KWin executables are available."
            if kde_ready else
            "This Recovery crash monitor currently supports KDE Plasma only. "
            "Launch Nexis from a KDE Plasma session and ensure plasmashell and KWin are installed; "
            "Nexis will not install a different desktop environment.", blocking=not kde_ready)

        systemd_ready = os.path.isdir("/run/systemd/system") and shutil.which("systemctl")
        add("systemd running", bool(systemd_ready),
            "Recovery installs system services and needs a running systemd system." if not systemd_ready
            else "systemd is running and can manage the Recovery services.",
            blocking=not bool(systemd_ready))

        report_progress("Detecting the active bootloader…")
        loader = boot_override or self._detect_recovery_bootloader()
        add("Supported bootloader", bool(loader),
            f"Detected {loader}; Nexis will add one Recovery entry to that loader only."
            if loader else
            "Could not identify one active Limine, GRUB, or systemd-boot setup. "
            "No bootloader will be installed or guessed.", blocking=not bool(loader))
        if loader == "grub" and not shutil.which("grub-mkconfig"):
            add("GRUB configuration tool", False,
                "The active GRUB setup needs grub-mkconfig to write its Recovery entry. "
                "Install or repair the grub package.",
                package="grub")
        if loader == "grub":
            grub_cfg = None
            for candidate in ("/boot/grub/grub.cfg", "/boot/grub2/grub.cfg"):
                try:
                    if os.path.isfile(candidate):
                        grub_cfg = candidate
                        break
                    env = os.environ.copy()
                    env["SUDO_ASKPASS"] = self._sudo_askpass_path
                    env["NEXIS_SUDO_ASKPASS_SOCKET"] = self._sudo_askpass_socket
                    result = subprocess.run(
                        ["sudo", "-A", "test", "-r", candidate], capture_output=True,
                        text=True, timeout=10, env=env)
                    if result.returncode == 0:
                        grub_cfg = candidate
                        break
                except (OSError, subprocess.TimeoutExpired):
                    continue
            add("GRUB configuration", bool(grub_cfg),
                f"Existing GRUB configuration is available at {grub_cfg}." if grub_cfg else
                "Could not read /boot/grub/grub.cfg or /boot/grub2/grub.cfg with administrator access; "
                "Nexis needs the active configuration path to regenerate the menu safely.",
                blocking=not bool(grub_cfg))
        if loader == "systemd-boot" and not shutil.which("bootctl"):
            add("systemd-boot tool", False,
                "The active systemd-boot setup needs bootctl to locate its EFI boot path.",
                package="systemd")

        report_progress("Checking the existing EFI partition…")
        efi_mount = efi_override or self._detect_recovery_efi_mount()
        if efi_override and not os.path.ismount(efi_override):
            efi_mount = None
        efi_writable = False
        if (not efi_mount and os.path.isdir("/sys/firmware/efi")
                and not shutil.which("efibootmgr")):
            add("EFI boot-entry reader", False,
                "Install efibootmgr so Nexis can match the active firmware entry to the "
                "correct mounted EFI partition. Installation remains blocked until that "
                "match is unambiguous.", package="efibootmgr")
        add("Active EFI System Partition", bool(efi_mount),
            f"Matched the active boot entry to the existing FAT EFI partition at {efi_mount}. "
            "No partition is created or formatted."
            if efi_mount else
            "Could not safely match the active bootloader to one mounted FAT EFI partition. "
            "Mount the existing EFI partition at /efi, /boot/efi, or /boot; if multiple "
            "EFI partitions are mounted, Nexis needs the active firmware entry's partition "
            "GUID to identify the right one. Nexis will not guess or create a partition.",
            blocking=not bool(efi_mount))
        if efi_mount:
            try:
                opts = subprocess.run(["findmnt", "-n", "-o", "OPTIONS", "--target", efi_mount],
                                      capture_output=True, text=True, timeout=5).stdout.strip()
            except (OSError, subprocess.TimeoutExpired):
                opts = ""
            writable = bool(opts) and "ro" not in opts.split(",")
            efi_writable = writable
            add("EFI partition writable", writable,
                (f"Recovery needs write access to the existing EFI partition. "
                 f"Remount it read-write with: sudo mount -o remount,rw {efi_mount}."
                 if not writable else
                 "The existing EFI partition is mounted read-write."),
                blocking=not writable)
            try:
                env = os.environ.copy()
                env["SUDO_ASKPASS"] = self._sudo_askpass_path
                env["NEXIS_SUDO_ASKPASS_SOCKET"] = self._sudo_askpass_socket
                result = subprocess.run(
                    ["sudo", "-A", "df", "--output=avail", "-B1", efi_mount],
                    capture_output=True, text=True, timeout=10, env=env)
                available = int(result.stdout.strip().splitlines()[-1]) if result.returncode == 0 else 0
                enough_space = available >= 8 * 1024 * 1024
            except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
                enough_space = False
            add("EFI free space", enough_space,
                "At least 8 MiB free is required for the Recovery core and boot files." if not enough_space
                else "Enough space is available for the Recovery files.", blocking=not enough_space)

        report_progress("Finding the installed kernel and initramfs…")
        from pathlib import Path
        kernel_report = self._recovery_kernel_inventory(loader)
        selected_kernel = kernel_report.get("selected")
        kernel = selected_kernel.get("kernel") if selected_kernel else None
        initramfs = selected_kernel.get("initramfs") if selected_kernel else None
        kernel_uuid = init_uuid = ""
        if kernel:
            try:
                env = os.environ.copy()
                env["SUDO_ASKPASS"] = self._sudo_askpass_path
                env["NEXIS_SUDO_ASKPASS_SOCKET"] = self._sudo_askpass_socket
                kernel_uuid_result = subprocess.run(
                    ["sudo", "-A", "findmnt", "-n", "-o", "UUID",
                     "--target", str(kernel)],
                    capture_output=True, text=True, timeout=10, env=env)
                init_uuid_result = subprocess.run(
                    ["sudo", "-A", "findmnt", "-n", "-o", "UUID",
                     "--target", str(initramfs)],
                    capture_output=True, text=True, timeout=10, env=env)
                if kernel_uuid_result.returncode == 0:
                    kernel_uuid = kernel_uuid_result.stdout.strip()
                if init_uuid_result.returncode == 0:
                    init_uuid = init_uuid_result.stdout.strip()
            except (OSError, subprocess.TimeoutExpired):
                pass
        kernel_assets_ready = bool(kernel and initramfs and kernel_uuid and init_uuid)
        kernel_candidates_text = "; ".join(
            f"kernel={item['kernel']} ({'EAC' if item['eac'] else 'supported'}, "
            f"package={item['package'] or 'unknown'}, "
            f"valid={'yes' if item['kernel_valid'] else 'no'}, "
            f"default_hits={item['default_hits']}, "
            f"initramfs={item['initramfs'] or 'unmatched'})"
            for item in kernel_report.get("candidates", [])) or "none"
        add("Installed kernel and initramfs", kernel_assets_ready,
            (f"Recovery selected {kernel.name} ({selected_kernel['package']}) and "
             f"{initramfs.name} because {kernel_report['reason']}."
             if kernel_assets_ready else
             f"{kernel_report['reason']} (loader={loader or 'unknown'}). "
             f"Candidates: {kernel_candidates_text}. "
             "Nexis will not choose by filename preference or modification time; "
             "select/configure one default boot entry and retry."),
            blocking=not kernel_assets_ready)
        if loader == "limine":
            report_progress("Checking the active Limine configuration…")
            limine_confs = [Path(p) for p in (
                "/boot/limine.conf", "/boot/limine/limine.conf",
                "/boot/efi/EFI/limine/limine.conf", "/efi/EFI/limine/limine.conf",
                "/boot/EFI/LIMINE/limine.conf", "/efi/EFI/LIMINE/limine.conf",
                "/boot/efi/EFI/LIMINE/limine.conf",
                "/boot/EFI/limine/limine.conf", "/boot/efi/EFI/BOOT/limine.conf",
                "/efi/EFI/BOOT/limine.conf", "/boot/EFI/BOOT/limine.conf",
                "/limine/limine.conf", "/limine.conf")]
            config_probe = (
                "import pathlib,sys\n"
                "for name in sys.argv[1:]:\n"
                " try: text=pathlib.Path(name).read_text(encoding='utf-8', errors='replace').lower()\n"
                " except OSError: continue\n"
                " if 'protocol: linux' in text and 'path:' in text:\n"
                "  print(name); break\n")
            env = os.environ.copy()
            env["SUDO_ASKPASS"] = self._sudo_askpass_path
            env["NEXIS_SUDO_ASKPASS_SOCKET"] = self._sudo_askpass_socket
            try:
                result = subprocess.run(
                    ["sudo", "-A", "/usr/bin/python3", "-c", config_probe,
                     *(str(path) for path in limine_confs)],
                    capture_output=True, text=True, timeout=12, env=env)
                limine_conf = (Path(result.stdout.strip())
                               if result.returncode == 0 and result.stdout.strip()
                               else None)
            except (OSError, subprocess.TimeoutExpired):
                limine_conf = None
            limine_config_ready = limine_conf is not None
            add("Limine configuration", limine_config_ready,
                f"Existing Limine configuration is readable at {limine_conf}." if limine_config_ready
                else "The active Limine configuration must contain a Linux entry and be readable "
                "before Nexis can safely add its Recovery entry.", blocking=not limine_config_ready)
        if loader == "systemd-boot" and kernel:
            boot_paths = []
            for flag in ("--print-boot-path", "--print-esp-path"):
                try:
                    result = subprocess.run(["bootctl", flag], capture_output=True,
                                            text=True, timeout=5)
                    if result.returncode == 0 and result.stdout.strip():
                        boot_paths.append(os.path.realpath(result.stdout.strip()))
                except (OSError, subprocess.TimeoutExpired):
                    pass
            boot_paths.append(efi_mount or "")
            kernel_on_boot_partition = False
            for path in boot_paths:
                try:
                    if os.path.commonpath((path, os.path.realpath(kernel))) == path:
                        kernel_on_boot_partition = True
                        break
                except ValueError:
                    continue
            add("systemd-boot kernel location", kernel_on_boot_partition,
                "The installed kernel is on systemd-boot's EFI/XBOOTLDR partition." if kernel_on_boot_partition
                else "systemd-boot can only load this Recovery entry if the kernel is on its "
                "EFI or XBOOTLDR partition. The installer will not copy or move your kernel.",
                blocking=not kernel_on_boot_partition)
        report_progress("Checking root filesystem and administrator access…")
        try:
            root = subprocess.run(["findmnt", "-n", "-o", "UUID", "/"],
                                  capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            root = ""
        add("Root filesystem UUID", bool(root),
            "The Recovery menu entry can point to the current root filesystem." if root
            else "Could not read the root filesystem UUID needed to boot the Recovery entry.",
            package="util-linux", blocking=not bool(root))

        if not self.sudo_ok:
            add("Administrator permission", False,
                "Administrator permission is needed to write EFI files and install system services.",
                blocking=True)
        else:
            add("Administrator permission", True,
                "Administrator permission is available for system-level installation.")

        return {"items": items, "packages": sorted(packages), "blockers": blockers,
                "loader": loader, "efi_mount": efi_mount,
                "efi_writable": efi_writable}

    def _build_recovery_page(self):
        self._recovery_installed = self._check_nexis_core_installed()
        # bootctl / efibootmgr / systemctl can take seconds. They are probed in
        # a background thread right after startup (see _refresh_recovery_status)
        # so building this page never freezes the window.
        self._recovery_detected_loader = None
        self._recovery_monitor_active = None
        self._recovery_probe_pending = True
        self._recovery_probe_gen = 0
        self._defer_until_ready(self._startup_recovery_probe)

        outer = Gtk.ScrolledWindow()
        outer.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        outer.set_vexpand(True)

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        page.set_margin_top(24); page.set_margin_bottom(32)
        page.set_margin_start(28); page.set_margin_end(28)

        # ── Title ──────────────────────────────────────────────────────────
        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        t = Gtk.Label(label="⛑  Recovery System")
        t.add_css_class("section-title"); t.set_halign(Gtk.Align.START)
        sub = Gtk.Label(
            label="Nexis copies its recovery engine to the EFI partition that is already "
                  "mounted on your system, then adds one entry to the bootloader it detects. "
                  "Choosing that entry starts your existing Linux kernel and root filesystem "
                  "in a text repair session. Nexis does not create, resize, format, or repartition "
                  "disks, and it does not install a second bootloader. Because it uses your "
                  "existing kernel and root filesystem, it cannot start if either one or the "
                  "selected bootloader is completely unavailable.")
        sub.add_css_class("recovery-sub"); sub.set_halign(Gtk.Align.START)
        sub.set_wrap(True); sub.set_xalign(0)
        title_box.append(t); title_box.append(sub)
        kernel_warning = Gtk.Label(
            label="⚠ Nexis will not automatically repair an EAC kernel. If Recovery detects one, "
                  "it will leave that kernel unchanged; remove it and reinstall a supported "
                  "kernel from Nexis's main installation page. On systems with multiple kernels, "
                  "automatic repair targets only the kernel currently running Recovery.")
        kernel_warning.add_css_class("recovery-warn")
        kernel_warning.set_halign(Gtk.Align.START)
        kernel_warning.set_xalign(0)
        kernel_warning.set_wrap(True)
        title_box.append(kernel_warning)
        page.append(title_box)

        # ── Status card ────────────────────────────────────────────────────
        self._recovery_status_card = self._build_recovery_status_card()
        page.append(self._recovery_status_card)

        # ── Action buttons ─────────────────────────────────────────────────
        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        btn_row.set_wrap(True) if hasattr(btn_row, 'set_wrap') else None

        self._recovery_install_btn = Gtk.Button(
            label="Install Recovery System" if not self._recovery_installed
                  else "✓ Recovery Installed")
        self._recovery_install_btn.add_css_class("btn-recovery-install")
        self._recovery_install_btn.connect("clicked", lambda _: self._show_recovery_install_overlay())
        self._gate_sudo_button(
            self._recovery_install_btn,
            lambda: not self._recovery_installed
                    and getattr(self, "_recovery_detected_loader", None) in
                    {"limine", "grub", "systemd-boot"})
        if self._recovery_installed:
            self._recovery_install_btn.set_tooltip_text(
                "Recovery is already installed. Uninstall it before installing again.")

        snap_btn = Gtk.Button(label="📸  Snapshot")
        snap_btn.add_css_class("btn-recovery-action")
        snap_btn.set_sensitive(self._recovery_installed)
        snap_btn.connect("clicked", lambda _: self._recovery_take_snapshot())
        self._gate_sudo_button(snap_btn, lambda: self._recovery_installed)

        check_btn = Gtk.Button(label="🔍  Check System")
        check_btn.add_css_class("btn-recovery-action")
        check_btn.set_sensitive(self._recovery_installed)
        check_btn.connect("clicked", lambda _: self._recovery_check_system())

        uninstall_btn = Gtk.Button(label="🗑  Uninstall")
        uninstall_btn.add_css_class("btn-recovery-action")
        uninstall_btn.set_sensitive(
            self._recovery_installed or bool(self._recovery_leftover_paths()))
        uninstall_btn.connect("clicked", lambda _: self._recovery_uninstall())
        self._recovery_snapshot_btn = snap_btn
        self._recovery_check_btn = check_btn
        self._recovery_uninstall_btn = uninstall_btn

        btn_row.append(self._recovery_install_btn)
        btn_row.append(snap_btn)
        btn_row.append(check_btn)
        btn_row.append(uninstall_btn)
        page.append(btn_row)

        actions_info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        actions_info.add_css_class("recovery-status-card")
        actions_title = Gtk.Label(label="What each Recovery action does")
        actions_title.add_css_class("recovery-title")
        actions_title.set_halign(Gtk.Align.START)
        actions_info.append(actions_title)
        action_details = [
            ("Install / Reinstall", "Runs the prerequisite checks first, then installs the Recovery files and one entry in the detected bootloader. Reinstall refreshes those Nexis files and services."),
            ("Snapshot", "Asks the Nexis recovery engine to save a system-state snapshot as a JSON file. It is a record for troubleshooting; it is not a disk image, backup of personal files, or automatic rollback."),
            ("Check System", "Runs Nexis diagnostics and prints the findings in the terminal panel. Use it to inspect system health; it does not make repairs automatically."),
            ("Uninstall", "Stops and removes Nexis Recovery services, its Nexis boot-menu entry, and its installed recovery files. It does not remove or format the EFI partition, change partitions, or uninstall your bootloader."),
        ]
        for name, detail in action_details:
            heading = Gtk.Label(label=name)
            heading.add_css_class("recovery-ok")
            heading.set_halign(Gtk.Align.START)
            description = Gtk.Label(label=detail)
            description.add_css_class("recovery-sub")
            description.set_halign(Gtk.Align.START)
            description.set_xalign(0)
            description.set_wrap(True)
            actions_info.append(heading)
            actions_info.append(description)
        page.append(actions_info)

        # ── What gets installed info box ───────────────────────────────────
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        info.add_css_class("recovery-status-card")

        info_title = Gtk.Label(label="What gets installed")
        info_title.add_css_class("recovery-title"); info_title.set_halign(Gtk.Align.START)

        steps_info = [
            ("1", "Recovery engine",
             "Nexis stages the recovery code, then installs a root-owned copy for its system "
             "checks and repair screen. The EFI copy is stored under EFI/nexis/nexis-core/ on your "
             "existing EFI filesystem."),
            ("2", "Python library",
             "The engine requires Python 3.11 or newer and Pydantic 2 or newer. The installer "
             "checks Pydantic and its package dependencies before it continues."),
            ("3", "One boot-menu entry",
             "Nexis detects the active Limine, GRUB, or systemd-boot setup and adds one Nexis "
             "Recovery entry to that loader only. It does not add GRUB when Limine is active."),
            ("4", "Boot health check",
             "A quiet check runs during startup before the desktop. Healthy boots continue "
             "without opening Recovery. If it finds a critical boot/system issue, Recovery "
             "opens on tty1 and asks before applying any repair."),
            ("5", "KDE crash monitor and repair screen",
             "A system service watches active KDE Plasma sessions. If Plasma shell or KWin "
             "stays stopped, it switches to a text repair screen on tty1. The screen shows "
             "recent logs and offers a clear recover-or-skip choice. Skipping makes no "
             "package changes and returns to the graphical boot."),
        ]
        for num, name, detail in steps_info:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            num_lbl = Gtk.Label(label=num)
            num_lbl.add_css_class("recovery-ok")
            num_lbl.set_size_request(22, -1)
            num_lbl.set_valign(Gtk.Align.START)
            text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            name_lbl = Gtk.Label(label=name)
            name_lbl.add_css_class("recovery-ok")
            name_lbl.set_halign(Gtk.Align.START)
            detail_lbl = Gtk.Label(label=detail)
            detail_lbl.add_css_class("recovery-sub")
            detail_lbl.set_halign(Gtk.Align.START)
            detail_lbl.set_xalign(0); detail_lbl.set_wrap(True)
            text_box.append(name_lbl); text_box.append(detail_lbl)
            row.append(num_lbl); row.append(text_box)
            info.append(row)

        info.insert_child_after(info_title, None)
        page.append(info)

        prerequisites = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        prerequisites.add_css_class("recovery-status-card")
        prerequisites_title = Gtk.Label(label="Before installation")
        prerequisites_title.add_css_class("recovery-title")
        prerequisites_title.set_halign(Gtk.Align.START)
        prerequisites.append(prerequisites_title)
        prerequisites_text = Gtk.Label(
            label="The installer checks Python and Pydantic, required system tools, "
                  "the active bootloader, the existing EFI partition, and the kernel "
                  "and root filesystem. Missing packages or libraries are listed with "
                  "an install button. Other problems explain what must be corrected; "
                  "Recovery installation stays paused until every required check passes.")
        prerequisites_text.add_css_class("recovery-sub")
        prerequisites_text.set_halign(Gtk.Align.START); prerequisites_text.set_xalign(0)
        prerequisites_text.set_wrap(True)
        prerequisites.append(prerequisites_text)
        page.append(prerequisites)

        monitor = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        monitor.add_css_class("recovery-status-card")
        monitor_title = Gtk.Label(label="KDE Plasma crash recovery")
        monitor_title.add_css_class("recovery-title")
        monitor_title.set_halign(Gtk.Align.START)
        monitor.append(monitor_title)
        monitor_text = Gtk.Label(
            label="This feature is for KDE Plasma only. While a Plasma session is "
                  "active, the monitor checks whether plasmashell and the KWin "
                  "compositor are still running. A process that remains stopped "
                  "for the detection period, or a shell that fails to start before "
                  "the startup grace period ends, is treated as a desktop failure. "
                  "It does not monitor GNOME or other desktop environments.")
        monitor_text.add_css_class("recovery-sub")
        monitor_text.set_halign(Gtk.Align.START); monitor_text.set_xalign(0)
        monitor_text.set_wrap(True)
        monitor.append(monitor_text)
        response_text = Gtk.Label(
            label="When it detects a failure, Nexis records diagnostic information "
                  "and switches to the text repair screen on tty1, using the same "
                  "installed kernel, root filesystem, and EFI setup. The screen "
                  "shows recent system logs and offers to reinstall the KDE Plasma "
                  "workspace and KWin packages only after you confirm. Package "
                  "installation still depends on pacman being able to use an enabled "
                  "repository or a local package cache. Restart the graphical session "
                  "or reboot after repair to check whether the desktop works again.")
        response_text.add_css_class("recovery-sub")
        response_text.set_halign(Gtk.Align.START)
        response_text.set_xalign(0)
        response_text.set_wrap(True)
        monitor.append(response_text)
        warning_text = Gtk.Label(
            label="⚠  Switching to tty1 stops the graphical login/session, so save "
                  "your work: unsaved changes can be lost. Reinstalling these "
                  "packages does not reset your home folder or Plasma settings, and "
                  "it may not fix a GPU driver, display configuration, disk, or "
                  "user-settings problem. Those causes may need manual diagnosis. "
                  "Recovery also cannot start if the kernel, root filesystem, or "
                  "bootloader is unavailable.")
        warning_text.add_css_class("recovery-warn")
        warning_text.set_halign(Gtk.Align.START); warning_text.set_xalign(0)
        warning_text.set_wrap(True)
        monitor.append(warning_text)
        page.append(monitor)

        outer.set_child(page)
        return outer

    def _build_recovery_status_card(self) -> Gtk.Box:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        loader_name = {"limine": "Limine", "grub": "GRUB",
                       "systemd-boot": "systemd-boot"}.get(
                           self._recovery_detected_loader, "Bootloader")
        card.add_css_class(
            "recovery-status-installed" if self._recovery_installed
            else "recovery-status-card")

        if self._recovery_installed:
            status = Gtk.Label(label="✓  Recovery System is installed")
            status.add_css_class("recovery-ok"); status.set_halign(Gtk.Align.START)
            monitor_active = getattr(self, "_recovery_monitor_active", None)
            if monitor_active is None:
                monitor = Gtk.Label(label="…  Checking KDE Plasma crash monitor")
                monitor.add_css_class("recovery-sub")
            else:
                monitor = Gtk.Label(label=("✓  KDE Plasma crash monitor is running"
                                          if monitor_active else
                                          "⚠  KDE Plasma crash monitor is stopped"))
                monitor.add_css_class("recovery-ok" if monitor_active else "recovery-warn")
            monitor.set_halign(Gtk.Align.START)
            loader_name = {"limine": "Limine", "grub": "GRUB",
                           "systemd-boot": "systemd-boot"}.get(
                               self._recovery_detected_loader, "Bootloader")

            snapshot_dirs = [
                "/var/lib/nexis-recovery/snapshots",
                os.path.expanduser("~/.local/share/nexis/snapshots"),
                "/nexis/snapshots",
                "/root/.local/share/nexis/snapshots",
            ]
            snapshot_files = {
                path
                for directory in snapshot_dirs
                if os.path.isdir(directory)
                for path in __import__("pathlib").Path(directory).glob("*.json")
            }
            snap_count = len(snapshot_files)
            detail = Gtk.Label(
                label=f"{loader_name} entry ready  •  "
                      f"{snap_count} snapshot(s)")
            detail.add_css_class("recovery-sub"); detail.set_halign(Gtk.Align.START)
            card.append(status); card.append(monitor); card.append(detail)
        else:
            status = Gtk.Label(label="⚠  Recovery System is not installed")
            status.add_css_class("recovery-warn"); status.set_halign(Gtk.Align.START)
            loader = {"limine": "Limine", "grub": "GRUB",
                      "systemd-boot": "systemd-boot"}.get(
                          self._recovery_detected_loader)
            if getattr(self, "_recovery_probe_pending", False) and not loader:
                detail_text = "Detecting bootloader…"
            elif loader:
                detail_text = f"Detected bootloader: {loader}. Nexis will add one Recovery entry there only."
            else:
                detail_text = "No supported bootloader detected. Installation needs Limine, GRUB, or systemd-boot."
            detail = Gtk.Label(label=detail_text)
            detail.add_css_class("recovery-sub"); detail.set_halign(Gtk.Align.START)
            detail.set_wrap(True); detail.set_xalign(0)
            card.append(status); card.append(detail)

        return card

    # Recovery-owned locations. /usr/lib/nexis/nexis-core is deliberately NOT here:
    # it is shared with the main app and is never removed by Recovery uninstall.
    _RECOVERY_UNITS = (
        "nexis-recovery.service", "nexis-recovery-tty.service",
        "nexis-recovery-boot-failure.service", "nexis-plasma-watch.service",
        "nexis-plasma-recovery.service")
    _RECOVERY_DIRS = (
        "/var/log/nexis-recovery", "/var/lib/nexis-recovery", "/usr/lib/nexis/venv")
    _RECOVERY_MARKER = "# NEXIS-RECOVERY-BEGIN"
    _RECOVERY_REMOVE_BLOCK_PY = (
        "import re,sys; p=sys.argv[1]; "
        "s=open(p,encoding='utf-8').read(); "
        "t,n=re.subn(r'(?ms)^# NEXIS-RECOVERY-BEGIN\\n.*?^# NEXIS-RECOVERY-END\\n?', '', s); "
        "n and open(p,'w',encoding='utf-8').write(t.rstrip()+'\\n')")

    def _recovery_discover_leftovers(self) -> dict:
        """Find Recovery-owned files that still exist (no root needed).

        Works without the manifest, so a half-removed install can still be
        cleaned up. Only exact, Recovery-named locations are ever reported.
        """
        found = {"manifest": [], "units": [], "dirs": [], "esp_cores": [],
                 "sdboot_entries": [], "marker_files": []}
        manifest = "/usr/lib/nexis/recovery-install.json"
        if os.path.lexists(manifest):
            found["manifest"].append(manifest)
        for unit in self._RECOVERY_UNITS:
            path = "/usr/lib/systemd/system/" + unit
            if os.path.lexists(path):
                found["units"].append(path)
        for path in self._RECOVERY_DIRS:
            if os.path.lexists(path):
                found["dirs"].append(path)
        limine_names = (("EFI", "LIMINE", "limine.conf"), ("EFI", "limine", "limine.conf"),
                        ("EFI", "BOOT", "limine.conf"))
        marker_candidates = ["/boot/limine.conf", "/boot/limine/limine.conf",
                             "/limine/limine.conf", "/limine.conf", "/etc/grub.d/40_custom"]
        for base in ("/efi", "/boot/efi", "/boot"):
            if not os.path.ismount(base):
                continue
            core = os.path.join(base, "EFI", "nexis", "nexis-core")
            if os.path.lexists(core) and not os.path.islink(core):
                found["esp_cores"].append(core)
            entry = os.path.join(base, "loader", "entries", "nexis-recovery.conf")
            if os.path.lexists(entry) and not os.path.islink(entry):
                found["sdboot_entries"].append(entry)
            marker_candidates.extend(os.path.join(base, *parts) for parts in limine_names)
        for path in dict.fromkeys(marker_candidates):
            try:
                if os.path.isfile(path) and not os.path.islink(path):
                    with open(path, encoding="utf-8", errors="replace") as handle:
                        if self._RECOVERY_MARKER in handle.read():
                            found["marker_files"].append(path)
            except OSError:
                pass
        return found

    def _recovery_leftover_paths(self) -> list:
        found = self._recovery_discover_leftovers()
        return [path for group in found.values() for path in group]

    def _recovery_leftover_script(self, found: dict) -> str:
        """One shell script that removes exactly the discovered Recovery files."""
        import shlex
        q = shlex.quote
        units = list(self._RECOVERY_UNITS)
        steps = ["systemctl stop " + " ".join(units) + " 2>/dev/null; true",
                 "systemctl disable " + " ".join(units) + " 2>/dev/null; true"]
        chain = []
        if found["units"]:
            chain.append("rm -f -- " + " ".join(q(x) for x in found["units"]))
        for path in found["marker_files"]:
            chain.append("python3 -c " + q(self._RECOVERY_REMOVE_BLOCK_PY) + " " + q(path))
        if any(p == "/etc/grub.d/40_custom" for p in found["marker_files"]):
            for cfg in ("/boot/grub/grub.cfg", "/boot/grub2/grub.cfg"):
                if os.path.isfile(cfg):
                    chain.append("grub-mkconfig -o " + q(cfg))
                    break
        for path in found["sdboot_entries"]:
            chain.append("{ test -L %s || rm -f -- %s; }" % (q(path), q(path)))
        for path in found["esp_cores"]:
            chain.append("{ test -L %s || rm -rf --one-file-system -- %s; }" % (q(path), q(path)))
        existing_dirs = [d for d in found["dirs"]]
        if existing_dirs:
            chain.append("rm -rf --one-file-system -- " + " ".join(q(x) for x in existing_dirs))
        if found["manifest"]:
            chain.append("rm -f -- " + q(found["manifest"][0]))
        chain.append("rmdir --ignore-fail-on-non-empty /usr/lib/nexis 2>/dev/null; true")
        chain.append("systemctl daemon-reload")
        return "; ".join(steps) + "; " + " && ".join(chain)

    def _recovery_run_privileged_script(self, script: str, password: str):
        """Run one privileged script using only the password from the Recovery
        dialog (sudo -S on stdin). Independent of the sudo bar and askpass."""
        import shlex
        env = os.environ.copy()
        env.pop("SUDO_ASKPASS", None)
        env.pop("NEXIS_SUDO_ASKPASS_SOCKET", None)
        holder = [password]
        if self._running:
            self._term_write("[busy — wait for current task]\n", "err")
            return
        operation_id = self._operation_manager.start("command")
        if operation_id is None:
            self._term_write("[busy — another conflicting operation is active]\n", "err")
            return
        self._running = True
        self._term_write("$ " + shlex.join(["sudo", "sh", "-c", script]) + "\n", "cmd_echo")

        def finish(success):
            self._operation_manager.finish(operation_id, success)
            self._running = False
            self._term_write("[done]\n" if success else "[failed]\n",
                             "ok" if success else "err")
            if success:
                self._term_write("Nexis Recovery files removed.\n", "ok")
            else:
                self._term_write(
                    "Recovery uninstall stopped after a command failed; inspect the output before retrying.\n",
                    "err")
            self._term_write("$ ", "prompt")
            self._log_history("system", "Nexis Recovery uninstall", "recovery uninstall",
                              status="Succeeded" if success else "Failed")
            self._refresh_recovery_status()
            return GLib.SOURCE_REMOVE

        def worker():
            success = False
            try:
                result = subprocess.run(
                    ["sudo", "-S", "-k", "-p", "", "sh", "-c", script],
                    input=(holder[0] or "") + "\n", capture_output=True, text=True,
                    timeout=180, env=env)
                out = (result.stdout or "") + (result.stderr or "")
                if out.strip():
                    GLib.idle_add(self._term_write,
                                  out if out.endswith("\n") else out + "\n", "stdout")
                success = result.returncode == 0
            except (OSError, subprocess.TimeoutExpired) as exc:
                GLib.idle_add(self._term_write, f"[uninstall error: {exc}]\n", "err")
            finally:
                holder[0] = None
                GLib.idle_add(finish, success)

        threading.Thread(target=worker, daemon=True).start()

    def _recovery_cleanup_leftovers(self, confirmed=False, sudo_validated=False,
                                    sudo_password=None):
        """Remove leftover Recovery files when there is no usable manifest."""
        found = self._recovery_discover_leftovers()
        paths = [path for group in found.values() for path in group]
        if not paths:
            self._term_write("No Nexis Recovery files were found.\n", "ok")
            self._refresh_recovery_status()
            return
        if not confirmed:
            self._confirm_managed_action(
                "recovery_uninstall", paths,
                lambda: self._recovery_cleanup_leftovers(confirmed=True))
            return
        if not sudo_validated:
            self._show_recovery_uninstall_password_dialog(
                lambda pw: self._recovery_cleanup_leftovers(
                    confirmed=True, sudo_validated=True, sudo_password=pw))
            return
        self._term_write("\n--- Removing leftover Nexis Recovery files ---\n", "info")
        self._recovery_run_privileged_script(
            self._recovery_leftover_script(found), sudo_password)

    def _check_nexis_core_installed(self) -> bool:
        """Recognize manifest-backed installs even if a service is damaged.

        A partial Recovery install must still expose Uninstall so users can
        clean it up or reinstall it. The manifest provides the loader and EFI
        paths needed for safe removal.
        """
        import json

        manifest_path = "/usr/lib/nexis/recovery-install.json"
        if not os.path.isfile(manifest_path):
            return False
        try:
            with open(manifest_path, encoding="utf-8") as manifest_file:
                manifest = json.load(manifest_file)
            return self._validate_recovery_manifest(manifest) is not None
        except (OSError, ValueError, TypeError):
            return False

    @staticmethod
    def _validate_recovery_manifest(manifest):
        """Return a sanitized manifest, or None; never trust its paths blindly."""
        if not isinstance(manifest, dict):
            return None
        if manifest.get("version") != NEXIS_RECOVERY_PAYLOAD_VERSION:
            return None
        loader = manifest.get("loader")
        efi_mount = manifest.get("efi_mount")
        entry = manifest.get("boot_entry_path")
        efi_core = manifest.get("efi_core_path")
        if loader not in {"limine", "grub", "systemd-boot"}:
            return None
        if efi_mount not in {"/efi", "/boot/efi", "/boot"}:
            return None
        def clean_path(value):
            if not isinstance(value, str) or not value.startswith("/") or "\x00" in value:
                return None
            normalized = os.path.normpath(value)
            return normalized if normalized == value else None
        entry, efi_core = clean_path(entry), clean_path(efi_core)
        expected_core = os.path.join(efi_mount, "EFI", "nexis", "nexis-core")
        if not entry or efi_core != expected_core:
            return None
        if loader == "grub":
            if entry != "/etc/grub.d/40_custom":
                return None
            grub_cfg = manifest.get("grub_config_path")
            if grub_cfg not in {"/boot/grub/grub.cfg", "/boot/grub2/grub.cfg"}:
                return None
        elif loader == "systemd-boot":
            # The installer places the entry under bootctl's XBOOTLDR (/boot)
            # or ESP path, which may differ from efi_mount (e.g. /efi).
            allowed_entries = {
                os.path.join(base, "loader", "entries", "nexis-recovery.conf")
                for base in (efi_mount, "/boot", "/efi", "/boot/efi")}
            if entry not in allowed_entries:
                return None
        else:
            allowed_entries = {
                "/boot/limine.conf", "/boot/limine/limine.conf",
                "/limine/limine.conf", "/limine.conf",
                os.path.join(efi_mount, "EFI", "LIMINE", "limine.conf"),
                os.path.join(efi_mount, "EFI", "limine", "limine.conf"),
                os.path.join(efi_mount, "EFI", "BOOT", "limine.conf"),
            }
            if entry not in allowed_entries:
                return None
        sanitized = dict(manifest)
        sanitized.update(loader=loader, efi_mount=efi_mount,
                         boot_entry_path=entry, efi_core_path=efi_core)
        return sanitized

    def _refresh_recovery_status(self):
        """Refresh the Recovery page after install/uninstall (or at startup).

        Whether Recovery is installed is a cheap file check, so it is updated
        immediately (callers rely on that). The slow probes (bootloader,
        service state) run in a background thread and update the page when done.
        """
        self._recovery_installed = self._check_nexis_core_installed()
        self._apply_recovery_status_ui()
        self._recovery_probe_gen = getattr(self, "_recovery_probe_gen", 0) + 1
        gen = self._recovery_probe_gen

        def probe():
            loader = self._detect_recovery_bootloader()
            monitor_active = None
            if self._check_nexis_core_installed():
                try:
                    monitor_active = subprocess.run(
                        ["systemctl", "is-active", "--quiet", "nexis-plasma-watch.service"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        timeout=5).returncode == 0
                except (OSError, subprocess.TimeoutExpired):
                    monitor_active = False
            GLib.idle_add(self._finish_recovery_probe, gen, loader, monitor_active)

        threading.Thread(target=probe, daemon=True, name="nexis-recovery-probe").start()

    def _startup_recovery_probe(self):
        self._refresh_recovery_status()
        return False

    def _finish_recovery_probe(self, gen, loader, monitor_active):
        if gen != self._recovery_probe_gen or getattr(self, "_shutting_down", False):
            return False                      # a newer probe superseded this one
        self._recovery_detected_loader = loader
        self._recovery_monitor_active = monitor_active
        self._recovery_probe_pending = False
        self._apply_recovery_status_ui()
        return False

    def _apply_recovery_status_ui(self):
        """Redraw the Recovery status card and button states from current state."""
        card = self._recovery_status_card
        child = card.get_first_child()
        while child:
            next_child = child.get_next_sibling()
            card.remove(child)
            child = next_child
        card.remove_css_class("recovery-status-card")
        card.remove_css_class("recovery-status-installed")
        fresh = self._build_recovery_status_card()
        for css in ("recovery-status-installed", "recovery-status-card"):
            if fresh.has_css_class(css):
                card.add_css_class(css)
        child = fresh.get_first_child()
        while child:
            next_child = child.get_next_sibling()
            fresh.remove(child)
            card.append(child)
            child = next_child

        # A completed install is shown by the status card and cannot be run a
        # second time accidentally.  Uninstalling re-enables this button.
        self._recovery_install_btn.set_label(
            "✓ Recovery Installed" if self._recovery_installed
            else "Install Recovery System")
        self._recovery_install_btn.set_sensitive(
            not self._recovery_installed and self.sudo_ok
            and self._recovery_detected_loader in
            {"limine", "grub", "systemd-boot"})
        self._recovery_install_btn.set_tooltip_text(
            "Recovery is already installed. Uninstall it before installing again."
            if self._recovery_installed else None)
        self._recovery_snapshot_btn.set_sensitive(self._recovery_installed and self.sudo_ok)
        self._recovery_check_btn.set_sensitive(self._recovery_installed)
        self._recovery_uninstall_btn.set_sensitive(
            self._recovery_installed or bool(self._recovery_leftover_paths()))

    # ── Recovery install overlay ──────────────────────────────────────────────

    @staticmethod
    def _build_recovery_cmdline(args, root_uuid, loader=None):
        """Build the kernel command line for the Recovery boot entry.

        Starts from the running system's command line, minus things that must
        not be copied into a *new* entry:
          * BOOT_IMAGE= / initrd= are injected by the bootloader for the
            current boot and would point the recovery kernel at the wrong files;
          * quiet/splash/rhgb hide the repair console, and the Plymouth splash
            is never quit when the default unit is the recovery terminal, so
            Plymouth is disabled for this entry.
        """
        import shlex
        drop_prefixes = ("systemd.unit=", "nexis_recovery", "BOOT_IMAGE=", "initrd=")
        drop_exact = {"quiet", "splash", "rhgb", "plymouth.enable=0"}
        kept = [a for a in args
                if a and not a.startswith(drop_prefixes) and a not in drop_exact]
        if not any(a.startswith("root=") for a in kept):
            kept.append(f"root=UUID={root_uuid}")
        kept.extend(("plymouth.enable=0", "nexis_recovery=1",
                     "systemd.unit=nexis-recovery-tty.service"))
        if loader == "grub":
            # GRUB parses the line as shell-like script.
            return " ".join(shlex.quote(a) for a in kept)

        def kernel_quote(arg):
            # Limine and systemd-boot pass the text to the kernel unchanged,
            # and the kernel only understands double quotes, not shell quoting.
            if not any(ch.isspace() for ch in arg):
                return arg
            key, sep, value = arg.partition("=")
            return f'{key}{sep}"{value}"' if sep else f'"{arg}"'
        return " ".join(kernel_quote(a) for a in kept)

    @staticmethod
    def _prepare_popup_window(popup, backdrop=None, card=None):
        """Make a popup window one uniform dark surface.

        These popups are real windows, so the dimming "backdrop" box that wraps
        the card (meant for in-window overlays) only produced a larger black
        rectangle around a smaller card. Drop it and let the card fill the
        window, which is itself styled as the card (see .nexis-popup).
        """
        popup.add_css_class("nexis-popup")
        if backdrop is not None:
            backdrop.remove_css_class("driver-warn-backdrop")
        if card is not None:
            card.add_css_class("nexis-popup-card")
            card.set_halign(Gtk.Align.FILL); card.set_valign(Gtk.Align.FILL)
            card.set_hexpand(True); card.set_vexpand(True)

    def _close_recovery_popup(self, popup):
        """Close a Recovery dialog window (or legacy stack overlay)."""
        if isinstance(popup, Gtk.Window):
            popup.close()
        elif popup is not None:
            self._stack_overlay.remove_overlay(popup)

    def _show_recovery_install_overlay(self, preflight=None):
        if not self._require_sudo(): return
        # Reuse a completed check when returning from the asynchronous final
        # gate. Re-running the full probe synchronously here froze GTK and
        # made Continue look like it had done nothing.
        if preflight is None:
            # The preflight runs ~16 system commands (bootctl, efibootmgr, lsblk,
            # findmnt ...). Doing that on the main thread froze the whole window
            # when Install was clicked. Run it in the background, show progress on
            # the button, and open the overlay when the result is ready.
            if getattr(self, "_recovery_preflight_busy", False):
                return
            self._recovery_preflight_busy = True
            self._recovery_install_btn.set_label("Checking system…")
            self._recovery_install_btn.set_sensitive(False)

            def preflight_done(result, error):
                self._recovery_preflight_busy = False
                self._apply_recovery_status_ui()     # restores label + button state
                if getattr(self, "_shutting_down", False):
                    return GLib.SOURCE_REMOVE
                if result is None:
                    self._term_write(
                        f"Could not check your system for Recovery install: {error}\n", "err")
                    self._term_write("$ ", "prompt")
                else:
                    self._show_recovery_install_overlay(result)
                return GLib.SOURCE_REMOVE

            def preflight_worker():
                result, error = None, ""
                try:
                    result = self._recovery_preflight()
                except Exception as exc:          # never leave the button stuck
                    error = str(exc) or exc.__class__.__name__
                GLib.idle_add(preflight_done, result, error)

            threading.Thread(target=preflight_worker, daemon=True,
                             name="nexis-recovery-preflight").start()
            return
        self._recovery_last_preflight = preflight
        detected_loader = preflight["loader"]
        efi_mount = preflight.get("efi_mount")
        popup = Adw.Window(transient_for=self, modal=True,
                           title="Install Nexis Recovery")
        popup.set_default_size(600, -1)
        popup.set_resizable(True)
        popup.set_decorated(False)

        # ── Backdrop ─────────────────────────────────────────────────────
        overlay = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        overlay.set_valign(Gtk.Align.FILL); overlay.set_halign(Gtk.Align.FILL)
        overlay.set_hexpand(True); overlay.set_vexpand(True)
        overlay.set_size_request(1, 1)
        overlay.add_css_class("driver-warn-backdrop")

        # ── Card ─────────────────────────────────────────────────────────
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.add_css_class("sound-wizard-card")
        card.set_halign(Gtk.Align.CENTER); card.set_valign(Gtk.Align.CENTER)
        card.set_size_request(600, -1)

        # Title
        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title_row.add_css_class("driver-warn-title-row")
        icon = Gtk.Label(label="⛑"); icon.add_css_class("driver-warn-icon")
        title = Gtk.Label(label="Install Recovery System")
        title.add_css_class("sound-wizard-title")
        title_row.append(icon); title_row.append(title)
        card.append(title_row)

        # Keep the result of a Continue click above the scroll area so a
        # failed preflight cannot look like a no-op when the user is scrolled
        # to the top of the long explanation.
        if getattr(self, "_recovery_prereq_note", ""):
            result_note = Gtk.Label(label=self._recovery_prereq_note)
            result_note.add_css_class("recovery-warn")
            result_note.set_halign(Gtk.Align.FILL)
            result_note.set_xalign(0)
            result_note.set_wrap(True)
            result_note.set_margin_start(18)
            result_note.set_margin_end(18)
            result_note.set_margin_top(8)
            result_note.set_margin_bottom(8)
            card.append(result_note)
            self._recovery_prereq_note = ""

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        body.add_css_class("sound-wizard-body")

        choice_title = Gtk.Label(label="Boot setup (Automatic detection recommended)")
        choice_title.add_css_class("recovery-title")
        choice_title.set_halign(Gtk.Align.START)
        body.append(choice_title)
        boot_choice = Gtk.ComboBoxText()
        for choice_id, choice_label in (("auto", "Automatic detection (recommended)"),
                                        ("limine", "Manual: Limine"),
                                        ("grub", "Manual: GRUB"),
                                        ("systemd-boot", "Manual: systemd-boot")):
            boot_choice.append(choice_id, choice_label)
        boot_choice.set_active_id("auto")
        body.append(boot_choice)
        efi_label = Gtk.Label(label=(
            f"EFI mount path (blank uses automatic detection: {efi_mount or 'none detected'})"))
        efi_label.add_css_class("recovery-sub")
        efi_label.set_halign(Gtk.Align.START)
        body.append(efi_label)
        efi_choice = Gtk.Entry()
        efi_choice.set_placeholder_text("For example: /efi or /boot/efi")
        efi_choice.set_text("")
        body.append(efi_choice)
        self._recovery_boot_choice = boot_choice
        self._recovery_efi_choice = efi_choice

        # What will be installed
        what_lbl = Gtk.Label(label="What this installs:")
        what_lbl.add_css_class("recovery-ok"); what_lbl.set_halign(Gtk.Align.START)
        body.append(what_lbl)

        loader_label = {"limine": "Limine", "grub": "GRUB",
                        "systemd-boot": "systemd-boot"}.get(
                            detected_loader, "not detected")
        WHAT = [
            ("1", "nexis-core engine",           "~/.local/share/nexis/"),
            ("2", "pydantic library",             "Python dependency"),
            ("3", "nexis-core on EFI partition",  "EFI/nexis/nexis-core/ under the mounted EFI path"),
            ("4", "Detected bootloader",            loader_label),
            ("5", "Boot menu entry",                f"Add Nexis Recovery to {loader_label} only"),
            ("6", "KDE Plasma crash monitor",       "Watch active Plasma sessions and open text recovery on a detected crash"),
            ("7", "systemd services",               "Quiet boot check, KDE crash monitor, and recovery screens for explicit selection or critical findings"),
        ]
        for num, name, detail in WHAT:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            n = Gtk.Label(label=num); n.add_css_class("recovery-sub"); n.set_size_request(16,-1)
            nm = Gtk.Label(label=name); nm.add_css_class("recovery-ok"); nm.set_halign(Gtk.Align.START)
            dt = Gtk.Label(label=f"— {detail}"); dt.add_css_class("recovery-sub"); dt.set_halign(Gtk.Align.START)
            row.append(n); row.append(nm); row.append(dt)
            body.append(row)

        check_title = Gtk.Label(label="Required packages and system checks")
        check_title.add_css_class("recovery-title")
        check_title.set_halign(Gtk.Align.START)
        body.append(check_title)
        for state, name, explanation in preflight["items"]:
            icon_text = {"ready": "✓", "missing": "⚠", "blocked": "⛔"}[state]
            line = Gtk.Label(label=f"{icon_text}  {name}: {explanation}")
            line.add_css_class("recovery-ok" if state == "ready" else "recovery-warn")
            line.set_halign(Gtk.Align.START); line.set_xalign(0)
            line.set_wrap(True)
            body.append(line)

        if preflight["packages"]:
            missing_text = Gtk.Label(
                label="Packages to install or repair: " + ", ".join(preflight["packages"]) +
                      ". Pacman resolves their library dependencies from your enabled "
                      "repositories or local cache and shows the transaction for review. "
                      "Nexis will recheck everything before enabling Continue.")
            missing_text.add_css_class("recovery-warn")
            missing_text.set_halign(Gtk.Align.START); missing_text.set_xalign(0)
            missing_text.set_wrap(True)
            body.append(missing_text)
        blocked_names = [name for state, name, _ in preflight["items"]
                         if state == "blocked"]
        if preflight["blockers"]:
            blocker_text = Gtk.Label(
                label="Install is disabled until these checks pass: "
                      + ", ".join(blocked_names) + ". Review the warnings above for the action needed.")
            blocker_text.add_css_class("recovery-warn")
            blocker_text.set_halign(Gtk.Align.START); blocker_text.set_xalign(0)
            blocker_text.set_wrap(True)
            body.append(blocker_text)

        if efi_mount and not preflight.get("efi_writable", False):
            remount_btn = Gtk.Button(label=f"Retry EFI write access ({efi_mount})")
            remount_btn.add_css_class("btn-recovery-action")
            remount_btn.set_halign(Gtk.Align.START)
            remount_btn.set_sensitive(self.sudo_ok)
            remount_btn.set_tooltip_text(
                "Try to remount the existing EFI partition read-write. If the filesystem reports errors, "
                "the remount can fail and must be repaired before Nexis can write boot files.")
            remount_btn.connect(
                "clicked", lambda _, mount=efi_mount: self._remount_recovery_efi(
                    popup, mount, continue_install=True))
            body.append(remount_btn)

        loader_warning = Gtk.Label(
            label=(f"✓  {loader_label} detected. Nexis will add one "
                   f"Recovery entry to {loader_label}; it will not install or add "
                   "GRUB or another bootloader." if detected_loader else
                   "⚠  No supported bootloader was detected. Installation is disabled "
                   "until Limine, GRUB, or systemd-boot is available and configured."))
        loader_warning.add_css_class("recovery-ok" if detected_loader else "recovery-warn")
        loader_warning.set_halign(Gtk.Align.START); loader_warning.set_xalign(0)
        loader_warning.set_wrap(True)
        body.append(loader_warning)

        # How it works
        sep2 = Gtk.Separator(); sep2.add_css_class("dim-sep"); body.append(sep2)

        how_lbl = Gtk.Label(label="How recovery works:")
        how_lbl.add_css_class("recovery-warn"); how_lbl.set_halign(Gtk.Align.START)
        body.append(how_lbl)

        HOW = [
            "🔵  Select 'Nexis Recovery' from the installed bootloader menu to "
            "start the existing installed kernel and root filesystem in text repair mode. "
            "The installer does not create a new partition or install a second bootloader.",
            "🟡  A quiet health check runs before the desktop: healthy boots do not "
            "open Recovery, while a critical finding opens the text repair screen "
            "and asks before changes. The KDE watcher "
            "only watches an active KDE session. If Plasma shell or a running KWin "
            "process stays stopped for about 12 seconds, it closes the graphical "
            "login and opens Nexis Recovery on tty1. A shell that never starts is "
            "flagged after a startup grace period.",
            "⚠️  This entry cannot recover a missing/unbootable kernel, an "
            "unavailable root filesystem, or a bootloader that cannot load it. "
            "The automatic repair offer reinstalls Plasma Workspace and KWin only "
            "after you confirm; graphics drivers and user settings may need manual work.",
            "🟢  No partition is created or formatted. The normal boot entry is kept, "
            "and Recovery uses only the detected Limine, GRUB, or systemd-boot menu.",
        ]
        for line in HOW:
            l = Gtk.Label(label=line); l.add_css_class("recovery-sub")
            l.set_halign(Gtk.Align.START); l.set_wrap(True); l.set_xalign(0)
            body.append(l)

        # Safety note
        sep3 = Gtk.Separator(); sep3.add_css_class("dim-sep"); body.append(sep3)

        safe_lbl = Gtk.Label(
            label="✓  No partition changes. No data deleted. "
                  "Uninstall Recovery from this page at any time.")
        safe_lbl.add_css_class("recovery-ok"); safe_lbl.set_halign(Gtk.Align.START)
        safe_lbl.set_wrap(True); safe_lbl.set_xalign(0)
        body.append(safe_lbl)

        crash_warning = Gtk.Label(
            label="⚠  If the KDE crash monitor triggers, it closes the graphical "
                  "session to take over tty1. Save your work before installing "
                  "Recovery; the package reinstall is offered for confirmation "
                  "and may not solve graphics-driver or settings problems.")
        crash_warning.add_css_class("recovery-warn")
        crash_warning.set_halign(Gtk.Align.START); crash_warning.set_xalign(0)
        crash_warning.set_wrap(True)
        body.append(crash_warning)

        body_scroll = Gtk.ScrolledWindow()
        body_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        body_scroll.set_min_content_height(220)
        body_scroll.set_max_content_height(580)
        body_scroll.set_propagate_natural_height(True)   # grow to fit, not clip the list
        body_scroll.set_child(body)
        card.append(body_scroll)

        # Buttons
        sep = Gtk.Separator(); sep.add_css_class("driver-warn-sep")
        card.append(sep)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        btn_row.add_css_class("driver-warn-btn-row")

        cancel_btn = Gtk.Button(label="Cancel")
        cancel_btn.add_css_class("driver-warn-cancel-btn")
        cancel_btn.connect("clicked", lambda _: self._close_recovery_popup(popup))
        self._recovery_install_cancel_btn = cancel_btn

        proceed_btn = Gtk.Button(label="Continue — Install Recovery System →")
        proceed_btn.add_css_class("btn-recovery-install")
        # Keep Continue clickable for a supported loader when authenticated.
        # Its handler reruns preflight and will not start installation until
        # all package and system checks pass; this lets users reach the clear
        # blocker/remediation message instead of encountering a dead control.
        can_continue = (self.sudo_ok and detected_loader in
                        {"limine", "grub", "systemd-boot"})
        proceed_btn.set_sensitive(can_continue)
        self._recovery_continue_btn = proceed_btn
        proceed_btn.connect(
            "clicked", lambda btn: self._continue_recovery_install(popup, btn))

        if preflight["packages"]:
            install_packages_btn = Gtk.Button(label="Install missing packages / libraries")
            install_packages_btn.add_css_class("btn-recovery-action")
            can_install_packages = bool(shutil.which("pacman"))
            install_packages_btn.set_sensitive(can_install_packages and self.sudo_ok)
            install_packages_btn.set_tooltip_text(
                "Runs pacman for the listed missing packages/libraries. Review and confirm pacman's transaction.")
            install_packages_btn.connect(
                "clicked", lambda _: self._install_recovery_prerequisites(
                    popup, preflight["packages"]))
        else:
            install_packages_btn = Gtk.Label(label="✓  No missing packages or libraries")
            install_packages_btn.add_css_class("recovery-ok")
            install_packages_btn.set_halign(Gtk.Align.CENTER)

        btn_row.append(cancel_btn)
        btn_row.append(install_packages_btn)
        btn_row.append(proceed_btn)
        card.append(btn_row)

        self._prepare_popup_window(popup, overlay, card)
        overlay.append(card)
        popup.set_content(overlay)
        self._make_popup_text_selectable(popup)
        popup.present()


    def _remount_recovery_efi(self, overlay, mount, continue_install=False):
        """Try a read-write remount, then refresh preflight or continue install."""
        import shlex
        if not self.sudo_ok:
            if continue_install:
                self._recovery_prereq_note = (
                    "Administrator authorization is needed. Enter your password in the "
                    "bar at the top and authenticate, then press Continue.")
                self._close_recovery_popup(overlay)
                self._show_recovery_install_overlay(
                    getattr(self, "_recovery_last_preflight", None))
            return
        if self._running:
            if continue_install:
                self._recovery_prereq_note = (
                    "Installation did not start because another terminal task is still running. "
                    "Wait for it to finish, then press Continue again.")
                self._close_recovery_popup(overlay)
                self._show_recovery_install_overlay(
                    getattr(self, "_recovery_last_preflight", None))
            return
        if continue_install:
            # Continue must keep the install popup visible while it handles
            # the only automatically recoverable blocker. Running this in
            # the terminal used to switch sections and made the click appear
            # to stop without explaining whether installation had started.
            if getattr(self, "_recovery_preflight_running", False):
                return
            self._recovery_preflight_running = True
            button = getattr(self, "_recovery_continue_btn", None)
            if button is not None:
                button.set_label("Checking EFI write access…")
                button.set_sensitive(False)
            cancel_btn = getattr(self, "_recovery_install_cancel_btn", None)
            if cancel_btn is not None:
                cancel_btn.set_sensitive(False)
                cancel_btn.set_label("Please wait…")

            def remount_worker():
                env = os.environ.copy()
                env["SUDO_ASKPASS"] = self._sudo_askpass_path
                env["NEXIS_SUDO_ASKPASS_SOCKET"] = self._sudo_askpass_socket
                try:
                    result = subprocess.run(
                        ["sudo", "-A", "mount", "-o", "remount,rw", mount],
                        capture_output=True, text=True, timeout=20, env=env)
                    succeeded = result.returncode == 0
                    detail = (result.stderr or result.stdout).strip()
                except (OSError, subprocess.TimeoutExpired) as exc:
                    succeeded = False
                    detail = str(exc)
                refreshed = None
                if succeeded:
                    try:
                        def show_progress(message):
                            def update():
                                if button is not None:
                                    button.set_label(message)
                                return GLib.SOURCE_REMOVE
                            GLib.idle_add(update)

                        refreshed = self._recovery_preflight(on_progress=show_progress)
                    except Exception as exc:
                        succeeded = False
                        detail = f"EFI remounted, but final checks failed: {exc}"
                GLib.idle_add(
                    self._finish_recovery_efi_remount, overlay, mount,
                    succeeded, detail, refreshed)

            threading.Thread(target=remount_worker, daemon=True).start()
            return
        self._close_recovery_popup(overlay)
        self._switch_tab("main")
        self._term_write(
            f"\n--- Checking write access to the existing EFI partition at {mount} ---\n"
            "Nexis will not format or change the partition.\n", "info")
        command = ["sudo", "-A", "mount", "-o", "remount,rw", mount]

        def finished(success):
            self._recovery_prereq_note = (
                f"The EFI partition at {mount} was remounted read-write. Requirements were checked again."
                if success else
                f"Could not remount {mount} read-write. Installation remains blocked. Review the terminal output; "
                "the filesystem may need repair before Nexis can write boot files.")
            self._switch_tab("recovery")
            self._show_recovery_install_overlay()

        self._run_internal_command(command, on_done=finished)

    def _finish_recovery_efi_remount(self, overlay, mount, succeeded, detail, preflight):
        """Continue in a modal, without returning to the confirmation dialog."""
        self._recovery_preflight_running = False
        if succeeded and preflight and not preflight["packages"] and not preflight["blockers"]:
            self._close_recovery_popup(overlay)
            self._show_recovery_progress_overlay()
            return GLib.SOURCE_REMOVE

        if succeeded and preflight and preflight["packages"]:
            self._close_recovery_popup(overlay)
            self._show_recovery_prerequisites_popup(preflight["packages"])
            return GLib.SOURCE_REMOVE

        if succeeded and preflight and any(
                name == "Installed kernel and initramfs"
                for state, name, _ in preflight["items"] if state == "blocked"):
            self._close_recovery_popup(overlay)
            self._show_recovery_prerequisites_popup([], repair_kernel=True)
            return GLib.SOURCE_REMOVE

        if succeeded and preflight:
            remaining = [name for state, name, _ in preflight["items"]
                         if state == "blocked"]
            if preflight["packages"]:
                remaining.append("packages: " + ", ".join(preflight["packages"]))
            reason = "Remaining checks: " + ", ".join(remaining)
        else:
            reason = "EFI remount failed" + (f": {detail}" if detail else ".")
        self._close_recovery_popup(overlay)
        self._show_recovery_install_result(
            "Recovery installation is not ready",
            f"Nexis tried to make {mount} writable, but installation did not start. {reason}.\n\n"
            "Fix the listed issue, then use Install Recovery System again.")
        return GLib.SOURCE_REMOVE


    def _show_recovery_install_result(self, title, detail):
        """Show a final prerequisite result without reopening the confirmation dialog."""
        dialog = Adw.AlertDialog.new(title, "")
        dialog.set_extra_child(self._selectable_popup_text(detail))
        dialog.add_response("close", "Close")
        dialog.set_default_response("close")
        dialog.set_close_response("close")
        self._present_modal_popup(dialog)

    def _install_recovery_prerequisites(self, overlay, packages):
        """Install required packages inside a modal, never in the task panel."""
        if self._running or not packages or not shutil.which("pacman"):
            return
        self._close_recovery_popup(overlay)
        self._show_recovery_prerequisites_popup(packages)

    def _show_recovery_prerequisites_popup(self, packages, repair_kernel=False):
        """Run package setup in a modal; optionally restore kernel boot assets."""
        popup = Adw.Window(transient_for=self, modal=True,
                           title=("Repairing Kernel and Initramfs" if repair_kernel
                                  else "Preparing Nexis Recovery"))
        popup.set_default_size(590, -1)
        popup.set_resizable(True)
        popup.set_decorated(False)

        overlay = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        overlay.set_hexpand(True); overlay.set_vexpand(True)
        overlay.add_css_class("driver-warn-backdrop")
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.add_css_class("sound-wizard-card")
        card.set_halign(Gtk.Align.CENTER); card.set_valign(Gtk.Align.CENTER)
        card.set_size_request(590, -1)

        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title_row.add_css_class("driver-warn-title-row")
        icon = Gtk.Label(label="⛑"); icon.add_css_class("driver-warn-icon")
        title = Gtk.Label(label=("Repairing Kernel and Initramfs"
                                 if repair_kernel else "Preparing Recovery Installation"))
        title.add_css_class("sound-wizard-title")
        title_row.append(icon); title_row.append(title)
        card.append(title_row)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body.add_css_class("sound-wizard-body")
        package_label = Gtk.Label(label=(
            "Finding the installed kernel package, reinstalling it, and rebuilding its initramfs."
            if repair_kernel else
            "Downloading and installing required packages: " + ", ".join(packages)))
        package_label.add_css_class("recovery-sub")
        package_label.set_halign(Gtk.Align.START); package_label.set_xalign(0)
        package_label.set_wrap(True)
        body.append(package_label)

        progress = Gtk.ProgressBar()
        progress.set_show_text(True); progress.set_text("0%")
        progress.set_fraction(0.0)
        body.append(progress)
        progress_label = Gtk.Label(label="Download / installation progress: 0%")
        progress_label.add_css_class("recovery-sub")
        progress_label.set_halign(Gtk.Align.START); progress_label.set_xalign(0)
        body.append(progress_label)

        output_view = Gtk.TextView()
        output_view.set_editable(False); output_view.set_cursor_visible(False)
        output_view.set_monospace(True); output_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        output_buffer = output_view.get_buffer()
        output_scroll = Gtk.ScrolledWindow()
        output_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        output_scroll.set_min_content_height(210)
        output_scroll.set_child(output_view)
        body.append(output_scroll)

        status_label = Gtk.Label(label="Starting pacman…")
        status_label.add_css_class("recovery-sub")
        status_label.set_halign(Gtk.Align.START); status_label.set_xalign(0)
        status_label.set_wrap(True); status_label.set_selectable(True)
        body.append(status_label)
        card.append(body)

        separator = Gtk.Separator(); separator.add_css_class("driver-warn-sep")
        card.append(separator)
        button_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        button_row.add_css_class("driver-warn-btn-row")
        close_button = Gtk.Button(label="Please wait…")
        close_button.add_css_class("driver-warn-cancel-btn")
        close_button.set_hexpand(True); close_button.set_sensitive(False)
        close_button.connect("clicked", lambda _: self._close_recovery_popup(popup))
        button_row.append(close_button)
        card.append(button_row)

        self._prepare_popup_window(popup, overlay, card)
        overlay.append(card)
        popup.set_content(overlay)
        popup.present()

        # Package hooks can take several minutes without printing a numeric
        # percentage (for example when rebuilding a Limine-managed initramfs).
        # Keep the progress bar visibly active while the worker runs.
        pulse_source = GLib.timeout_add(
            100, lambda: (progress.pulse(), GLib.SOURCE_CONTINUE)[1])
        progress.set_pulse_step(0.08)
        progress.set_text("Working…")
        progress_label.set_label("Download / installation progress: working…")

        def append_output(text, percent=None):
            def update():
                end = output_buffer.get_end_iter()
                output_buffer.insert(end, text)
                output_view.scroll_to_iter(output_buffer.get_end_iter(), 0.0, False, 0.0, 1.0)
                if percent is not None:
                    progress.set_fraction(percent / 100)
                    progress.set_text(f"{percent}%")
                    progress_label.set_label(
                        f"Download / installation progress: {percent}%")
                return GLib.SOURCE_REMOVE
            GLib.idle_add(update)

        def worker():
            env = os.environ.copy()
            env["SUDO_ASKPASS"] = self._sudo_askpass_path
            env["NEXIS_SUDO_ASKPASS_SOCKET"] = self._sudo_askpass_socket
            last_percent = 0
            output = ""
            detail = ""
            commands = []
            succeeded = False

            if repair_kernel:
                try:
                    release_result = subprocess.run(
                        ["uname", "-r"], capture_output=True, text=True, timeout=10)
                    if release_result.returncode != 0:
                        raise RuntimeError("could not determine the running kernel release")
                    release = release_result.stdout.strip()
                    if not release or "/" in release or ".." in release:
                        raise RuntimeError("kernel release returned an invalid value")
                    ownership = subprocess.run(
                        ["pacman", "-Qo", f"/usr/lib/modules/{release}"],
                        capture_output=True, text=True, timeout=10)
                    owner_match = (re.search(r"is owned by\s+([^\s]+)", ownership.stdout)
                                   if ownership.returncode == 0 else None)
                    package = owner_match.group(1) if owner_match else ""
                    if "eac" in package.lower() or "eac" in release.lower():
                        detail = (
                            f"The running kernel is EAC ({package}). Nexis will not repair or "
                            "replace it automatically. Remove it and install a supported "
                            "kernel from Nexis's main installation page.")
                        append_output(detail + "\n")
                        succeeded = False
                        command = None
                    elif not package:
                        detail = (
                            "Nexis could not identify the package owning the running main kernel. "
                            "No kernel files were changed.")
                        append_output(detail + "\n")
                        succeeded = False
                        command = None
                    else:
                        package_targets = self._validated_package_targets([package])
                        if not package_targets:
                            raise RuntimeError("kernel package owner is not a valid package identifier")
                        append_output(
                            f"Reinstalling {package_targets[0]} and rebuilding initramfs…\n")
                        commands = [
                            ["sudo", "-A", "pacman", "-S", "--noconfirm", "--",
                             package_targets[0]],
                        ]
                        # CachyOS/Limine rebuilds initramfs in the package hook
                        # and may not install mkinitcpio presets. Calling
                        # `mkinitcpio -P` unconditionally then fails with
                        # "No presets found" even though the hook succeeded.
                        preset_dir = "/etc/mkinitcpio.d"
                        has_presets = (os.path.isdir(preset_dir) and any(
                            name.endswith(".preset") for name in os.listdir(preset_dir)))
                        if has_presets:
                            commands.append(["sudo", "-A", "mkinitcpio", "-P"])
                        else:
                            append_output(
                                "No mkinitcpio presets found; the kernel package hook will rebuild the initramfs.\n")
                except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
                    detail = f"Could not identify the installed kernel package: {exc}"
                    append_output(detail + "\n")
                    succeeded = False
                    commands = []
            else:
                package_targets = self._validated_package_targets(packages)
                if not package_targets:
                    detail = "No valid package targets were provided."
                    append_output(detail + "\n")
                else:
                    commands = [
                        ["sudo", "-A", "pacman", "-S", "--needed", "--noconfirm",
                         "--", *package_targets]
                    ]
            try:
                if commands:
                    succeeded = True
                for command in commands:
                    process = subprocess.Popen(
                        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        text=True, bufsize=1, env=env)
                    for line in iter(process.stdout.readline, ""):
                        output += line
                        percentages = [int(value) for value in re.findall(r"(?<!\d)(\d{1,3})%", line)]
                        if percentages:
                            last_percent = max(last_percent, min(100, max(percentages)))
                        append_output(line, last_percent)
                    process.stdout.close()
                    succeeded = process.wait() == 0
                    if not succeeded:
                        detail = f"Command failed with exit status {process.returncode}: {command[2]}"
                        break
            except (OSError, subprocess.SubprocessError) as exc:
                succeeded = False
                output += f"\n{exc}\n"
                append_output(f"\n{exc}\n")

            refreshed = None
            if succeeded:
                try:
                    refreshed = self._recovery_preflight(
                        on_progress=lambda message: append_output(
                            f"Checking requirements: {message}\n"))
                    if refreshed:
                        for state, name, reason in refreshed["items"]:
                            if state == "blocked":
                                append_output(f"Blocked — {name}: {reason}\n")
                except Exception as exc:
                    detail = f"Package installation completed, but the final checks failed: {exc}"
            GLib.idle_add(
                self._finish_recovery_prerequisites, popup, close_button, progress,
                progress_label, status_label, succeeded, refreshed, detail, output,
                pulse_source)

        self._start_tracked_worker(worker, name="nexis-recovery-prerequisites")

    def _finish_recovery_prerequisites(self, popup, close_button, progress,
                                       progress_label, status_label, succeeded,
                                       preflight, detail, output, pulse_source=None):
        """Continue directly to installation after modal prerequisite setup."""
        if pulse_source is not None:
            GLib.source_remove(pulse_source)
        if succeeded and preflight and not preflight["packages"] and not preflight["blockers"]:
            progress.set_fraction(1.0); progress.set_text("100%")
            progress_label.set_label("Download / installation progress: 100% — complete")
            status_label.set_label("Requirements are ready. Starting Nexis Recovery installation…")
            status_label.remove_css_class("recovery-err")
            status_label.add_css_class("recovery-ok")
            self._close_recovery_popup(popup)
            self._show_recovery_progress_overlay()
            return GLib.SOURCE_REMOVE

        if succeeded and preflight:
            blocked = [f"{name}: {reason}" for state, name, reason
                       in preflight["items"] if state == "blocked"]
            missing = preflight["packages"]
            reasons = []
            if missing:
                reasons.append("packages still missing: " + ", ".join(missing))
            if blocked:
                reasons.append("system checks: " + "; ".join(blocked))
            detail = "; ".join(reasons) or "a required Recovery check still failed"
        elif not detail:
            detail = "pacman could not complete the package transaction"
        progress.set_text("Stopped")
        progress_label.set_label("Download / installation progress: stopped")
        status_label.set_label("Recovery installation did not start: " + detail)
        status_label.remove_css_class("recovery-sub")
        status_label.add_css_class("recovery-err")
        close_button.set_label("Close")
        close_button.set_sensitive(True)
        return GLib.SOURCE_REMOVE

    def _continue_recovery_install(self, overlay, button):
        """Recheck requirements off the UI thread, then continue safely."""
        if getattr(self, "_recovery_preflight_running", False):
            return
        boot_widget = getattr(self, "_recovery_boot_choice", None)
        efi_widget = getattr(self, "_recovery_efi_choice", None)
        boot_id = boot_widget.get_active_id() if boot_widget else "auto"
        self._recovery_selected_boot = None if boot_id in (None, "auto") else boot_id
        efi_text = efi_widget.get_text().strip() if efi_widget else ""
        self._recovery_selected_efi = efi_text or None
        self._recovery_preflight_running = True
        button.set_label("Checking requirements…")
        button.set_sensitive(False)
        cancel_btn = getattr(self, "_recovery_install_cancel_btn", None)
        if cancel_btn is not None:
            cancel_btn.set_sensitive(False)
            cancel_btn.set_label("Please wait…")

        def worker():
            try:
                def show_progress(message):
                    def update():
                        button.set_label(message)
                        return GLib.SOURCE_REMOVE
                    GLib.idle_add(update)

                preflight = self._recovery_preflight(
                    on_progress=show_progress,
                    boot_override=self._recovery_selected_boot,
                    efi_override=self._recovery_selected_efi)
                error = ""
            except Exception as exc:
                preflight = None
                error = str(exc)
            GLib.idle_add(
                self._finish_recovery_continue, overlay, button, preflight, error)

        self._start_tracked_worker(worker, name="nexis-recovery-preflight")

    def _finish_recovery_continue(self, overlay, button, preflight, error):
        """Handle the asynchronous preflight result on GTK's main thread."""
        self._recovery_preflight_running = False
        if error or preflight is None:
            self._close_recovery_popup(overlay)
            self._show_recovery_install_result(
                "Recovery checks could not finish",
                "Could not complete the final Recovery checks: " + (error or "unknown error"))
            return GLib.SOURCE_REMOVE
        blocked_names = [name for state, name, _ in preflight["items"]
                         if state == "blocked"]
        if ("EFI partition writable" in blocked_names
                and preflight.get("efi_mount") and self.sudo_ok):
            self._remount_recovery_efi(
                overlay, preflight["efi_mount"], continue_install=True)
            return GLib.SOURCE_REMOVE
        if self._running:
            self._close_recovery_popup(overlay)
            self._show_recovery_install_result(
                "Recovery installation is busy",
                "Installation did not start because another task is still running. "
                "Wait for it to finish, then use Install Recovery System again.")
            return GLib.SOURCE_REMOVE
        if preflight["packages"]:
            self._close_recovery_popup(overlay)
            self._show_recovery_prerequisites_popup(preflight["packages"])
            return GLib.SOURCE_REMOVE
        if "Installed kernel and initramfs" in blocked_names:
            # This is safe to automate only after the other package/tool
            # prerequisites are ready.  The repair modal identifies the
            # running kernel's owning package; it never guesses among several
            # installed kernels.
            self._close_recovery_popup(overlay)
            self._show_recovery_prerequisites_popup([], repair_kernel=True)
            return GLib.SOURCE_REMOVE
        if preflight["blockers"]:
            self._close_recovery_popup(overlay)
            blocked_names = [name for state, name, _ in preflight["items"]
                             if state == "blocked"]
            self._show_recovery_install_result(
                "Recovery installation is not ready",
                "Installation did not start because these checks need attention:\n\n• "
                + "\n• ".join(blocked_names)
                + "\n\nFix them, then use Install Recovery System again.")
            return GLib.SOURCE_REMOVE
        self._close_recovery_popup(overlay)
        if not self.sudo_ok:
            self._show_recovery_install_result(
                "Administrator authorization needed",
                "Enter your password in the bar at the top and authenticate, then use "
                "Install Recovery System to start the Recovery setup.")
            return GLib.SOURCE_REMOVE
        self._show_recovery_progress_overlay()
        return GLib.SOURCE_REMOVE


    # ── Recovery progress overlay ─────────────────────────────────────────────

    def _show_recovery_progress_overlay(self):
        if not self._require_sudo(): return
        operation_id = self._operation_manager.start("recovery_install")
        if operation_id is None:
            self._show_recovery_install_result(
                "Recovery installation is busy",
                "Another conflicting Nexis operation is still active. Wait for it to finish, then retry.")
            return
        self._active_operation_id = operation_id
        self._running = True
        popup = Adw.Window(transient_for=self, modal=True,
                           title="Installing Nexis Recovery")
        # Installation used to be easy to miss because the only detailed
        # output was the main window's task area.  Keep the full progress and
        # the resulting file list in this modal instead.
        popup.set_default_size(560, -1)
        popup.set_resizable(True)
        popup.set_decorated(False)
        overlay = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        overlay.set_valign(Gtk.Align.FILL); overlay.set_halign(Gtk.Align.FILL)
        overlay.set_hexpand(True); overlay.set_vexpand(True)
        overlay.set_size_request(1, 1)
        overlay.add_css_class("driver-warn-backdrop")

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.add_css_class("sound-wizard-card")
        card.set_halign(Gtk.Align.CENTER); card.set_valign(Gtk.Align.CENTER)
        card.set_size_request(560, -1)

        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title_row.add_css_class("driver-warn-title-row")
        icon = Gtk.Label(label="⛑"); icon.add_css_class("driver-warn-icon")
        title = Gtk.Label(label="Installing Recovery System…")
        title.add_css_class("sound-wizard-title")
        title_row.append(icon); title_row.append(title)
        card.append(title_row)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.add_css_class("sound-wizard-body")

        # Progress bar
        self._recovery_progress = Gtk.ProgressBar()
        self._recovery_progress.add_css_class("recovery-progress")
        self._recovery_progress.set_hexpand(True)
        self._recovery_progress.set_show_text(True)
        self._recovery_progress.set_text("0%")
        body.append(self._recovery_progress)

        self._recovery_progress_label = Gtk.Label(
            label="Download / installation progress: 0%")
        self._recovery_progress_label.add_css_class("recovery-sub")
        self._recovery_progress_label.set_halign(Gtk.Align.START)
        self._recovery_progress_label.set_xalign(0)
        body.append(self._recovery_progress_label)

        # Step labels
        STEPS = [
            ("install_pydantic",      "Install pydantic (Python dependency)"),
            ("install_nexis_core",    "Copy nexis-core to ~/.local/share/nexis/"),
            ("create_efi_dir",        "Find and prepare the EFI partition"),
            ("copy_nexis_efi",        "Copy nexis-core to EFI partition"),
            ("install_systemd_svc",   "Install nexis-recovery.service"),
            ("enable_systemd_svc",    "Enable recovery services"),
            ("register_efi_entry",    "Add Nexis Recovery to the bootloader menu"),
            ("write_manifest",        "Save Recovery installation details"),
        ]

        self._recovery_step_labels = {}
        for step_id, step_name in STEPS:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            dot = Gtk.Label(label="○")
            dot.add_css_class("recovery-step-wait")
            dot.set_size_request(14, -1)
            lbl = Gtk.Label(label=step_name)
            lbl.add_css_class("recovery-step-wait")
            lbl.set_halign(Gtk.Align.START); lbl.set_hexpand(True)
            row.append(dot); row.append(lbl)
            body.append(row)
            self._recovery_step_labels[step_id] = (dot, lbl)

        files_title = Gtk.Label(label="Installed or updated files")
        files_title.add_css_class("recovery-title")
        files_title.set_halign(Gtk.Align.START)
        body.append(files_title)

        self._recovery_install_summary_lbl = Gtk.Label(
            label="File locations will appear here as each install step completes.")
        self._recovery_install_summary_lbl.add_css_class("recovery-sub")
        self._recovery_install_summary_lbl.set_halign(Gtk.Align.START)
        self._recovery_install_summary_lbl.set_xalign(0)
        self._recovery_install_summary_lbl.set_wrap(True)
        body.append(self._recovery_install_summary_lbl)

        self._recovery_installed_files_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=6)
        files_scroll = Gtk.ScrolledWindow()
        files_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        files_scroll.set_min_content_height(110)
        files_scroll.set_max_content_height(190)
        files_scroll.set_child(self._recovery_installed_files_box)
        body.append(files_scroll)

        self._recovery_status_lbl = Gtk.Label(label="Starting…")
        self._recovery_status_lbl.add_css_class("recovery-sub")
        self._recovery_status_lbl.set_halign(Gtk.Align.START)
        self._recovery_status_lbl.set_xalign(0)
        self._recovery_status_lbl.set_wrap(True)
        self._recovery_status_lbl.set_selectable(True)
        body.append(self._recovery_status_lbl)

        card.append(body)

        # Close button (disabled until done)
        sep = Gtk.Separator(); sep.add_css_class("driver-warn-sep")
        card.append(sep)
        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        btn_row.add_css_class("driver-warn-btn-row")
        self._recovery_close_btn = Gtk.Button(label="Please wait…")
        self._recovery_close_btn.add_css_class("driver-warn-cancel-btn")
        self._recovery_close_btn.set_hexpand(True)
        self._recovery_close_btn.set_sensitive(False)
        self._recovery_close_btn.connect(
            "clicked", lambda _: self._close_recovery_popup(popup))
        btn_row.append(self._recovery_close_btn)
        card.append(btn_row)

        self._prepare_popup_window(popup, overlay, card)
        overlay.append(card)
        popup.set_content(overlay)
        popup.present()

        # Start installation in background
        self._start_tracked_worker(
            self._run_recovery_install,
            args=(STEPS, getattr(self, "_recovery_selected_boot", None),
                  getattr(self, "_recovery_selected_efi", None), operation_id),
            name="nexis-recovery-install")

    def _set_recovery_step(self, step_id, state):
        """state: 'run' | 'done' | 'err'"""
        if step_id not in self._recovery_step_labels:
            return
        dot, lbl = self._recovery_step_labels[step_id]
        icons  = {"run": "●", "done": "✓", "err": "✗"}
        styles = {"run": "recovery-step-run", "done": "recovery-step-done",
                  "err": "recovery-step-err"}
        for s in ("recovery-step-wait", "recovery-step-run",
                  "recovery-step-done", "recovery-step-err"):
            dot.remove_css_class(s); lbl.remove_css_class(s)
        dot.set_label(icons.get(state, "○"))
        dot.add_css_class(styles.get(state, "recovery-step-wait"))
        lbl.add_css_class(styles.get(state, "recovery-step-wait"))

    def _add_recovery_install_record(self, description, location):
        """Show one completed Recovery install action in the modal."""
        files_box = getattr(self, "_recovery_installed_files_box", None)
        if files_box is None:
            return GLib.SOURCE_REMOVE
        row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        description_lbl = Gtk.Label(label=f"✓  {description}")
        description_lbl.add_css_class("recovery-ok")
        description_lbl.set_halign(Gtk.Align.START)
        description_lbl.set_xalign(0)
        description_lbl.set_wrap(True)
        location_lbl = Gtk.Label(label=f"    {location}")
        location_lbl.add_css_class("recovery-sub")
        location_lbl.set_halign(Gtk.Align.START)
        location_lbl.set_xalign(0)
        location_lbl.set_wrap(True)
        location_lbl.set_selectable(True)
        row.append(description_lbl)
        row.append(location_lbl)
        files_box.append(row)
        return GLib.SOURCE_REMOVE

    def _run_recovery_install(self, steps, boot_override=None, efi_override=None,
                              operation_id=None):
        """
        Install recovery files on the existing EFI partition and add a native
        bootloader-menu entry for the installed kernel/root filesystem.
        """
        import json, re, shlex, tempfile, uuid, time
        from pathlib import Path

        total     = len(steps)
        stage_tag = uuid.uuid4().hex
        system_nexis_dir_preexisting = os.path.isdir("/usr/lib/nexis")
        preexisting_install = bool(
            getattr(self, "_recovery_installed", False)
            or os.path.isfile("/usr/lib/nexis/recovery-install.json")
            or os.path.isfile("/usr/lib/nexis/nexis-core/nexis/cli.py"))
        nexis_dir = os.path.expanduser("~/.local/share/nexis")
        nexis_dir_preexisting = os.path.isdir(nexis_dir)
        nexis_dir_created = False
        local_core = os.path.join(nexis_dir, "nexis-core")
        local_core_backup = local_core + f".nexis-backup-{stage_tag}"
        local_core_preexisting = False
        local_core_replaced = False
        local_core_touched = False
        venv_created = False
        system_nexis_dir_created = False
        recovery_log_dir_created = False
        recovery_state_dir_created = False
        recovery_snapshot_dir_created = False
        efi_mount = None
        efi_dir   = None
        efi_dir_created = False
        efi_core_preexisting = False
        system_core_preexisting = False
        system_core_touched = False
        loader    = None
        boot_entry_path = None
        grub_config_path = None
        recovery_python = "/usr/bin/python3"
        system_core = "/usr/lib/nexis/nexis-core"
        errors    = []
        file_backups = []
        directory_backups = []
        new_files = []
        install_records = []
        rollback_failures = []
        rollback_attempted = False
        rollback_complete = False
        journal_path = "/var/lib/nexis-recovery/install-journal.json"
        completed_steps = []
        operations = []
        verification_status = {
            "INSTALLATION_SUCCESSFUL": "NOT_VERIFIED",
            "FILESYSTEM_VALIDATED": "NOT_CHECKED",
            "KERNEL_VALIDATED": "NOT_CHECKED",
            "INITRAMFS_VALIDATED": "NOT_CHECKED",
            "BOOT_ENTRY_REGISTERED": "NOT_CHECKED",
            "BOOT_ENTRY_DISCOVERABLE": "NOT_CHECKED",
            "RECOVERY_BOOT_NOT_TESTED": "YES",
            "RECOVERY_BOOT_VERIFIED": "NO",
        }

        def ui(fn):            GLib.idle_add(fn)
        def progress(n):
            fraction = n / total
            percent = round(fraction * 100)

            def update():
                self._recovery_progress.set_fraction(fraction)
                self._recovery_progress.set_text(f"{percent}%")
                self._recovery_progress_label.set_label(
                    f"Download / installation progress: {percent}%")
                return GLib.SOURCE_REMOVE

            ui(update)
        def status(t):         ui(lambda: self._recovery_status_lbl.set_label(t))
        def step_state(sid, st): ui(lambda: self._set_recovery_step(sid, st))

        def record_install(description, location):
            """Keep an accurate, user-visible list of completed destinations."""
            install_records.append((description, location))
            ui(lambda: self._add_recovery_install_record(description, location))

        def run(cmd, timeout=120):
            """Run a shell command, return (ok, stdout, stderr)."""
            try:
                env = os.environ.copy()
                env["SUDO_ASKPASS"] = self._sudo_askpass_path
                env["NEXIS_SUDO_ASKPASS_SOCKET"] = self._sudo_askpass_socket
                if isinstance(cmd, list) and cmd and cmd[0] == "sudo" and "-A" not in cmd[1:3]:
                    cmd = ["sudo", "-A", *cmd[1:]]
                r = subprocess.run(
                    cmd, shell=isinstance(cmd, str),
                    capture_output=True, text=True, timeout=timeout, env=env)
                return r.returncode == 0, r.stdout.strip(), r.stderr.strip()
            except subprocess.TimeoutExpired:
                return False, "", "timeout"
            except Exception as exc:
                return False, "", str(exc)

        # Record the state before any Recovery step can change this shared
        # path. Rollback decisions are based on changes made by this run, not
        # on whether a later install step happened to execute.
        system_core_preexisting = (
            run(["sudo", "test", "-e", system_core])[0]
            or run(["sudo", "test", "-L", system_core])[0])

        def rollback_run(cmd, timeout=120):
            """Rollback failures are actionable and must never be silent."""
            ok, _out, rollback_err = run(cmd, timeout=timeout)
            if not ok:
                rollback_failures.append(
                    f"rollback {' '.join(map(str, cmd))}: {rollback_err or 'failed'}")
            return ok

        def rollback_owned_file(active_path, backup_path="", expected_hash=""):
            """Mutate a rollback file only when its transaction ownership is provable."""
            if not expected_hash or not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
                rollback_failures.append(
                    f"rollback refused {active_path}: transaction has no verified file hash")
                return False
            check_script = (
                "import hashlib,os,stat,sys\n"
                "active,backup,tag,expected,new_hash=sys.argv[1:]\n"
                "def digest(path):\n"
                " st=os.lstat(path)\n"
                " if not stat.S_ISREG(st.st_mode): raise RuntimeError('not a regular file: '+path)\n"
                " h=hashlib.sha256()\n"
                " with open(path,'rb') as f:\n"
                "  for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)\n"
                " return h.hexdigest()\n"
                "if backup:\n"
                " if backup != active+'.nexis-backup-'+tag: raise SystemExit('backup path is outside transaction manifest')\n"
                " if digest(backup)!=expected: raise SystemExit('backup integrity mismatch')\n"
                " if os.path.lexists(active):\n"
                "  if digest(active)!=sys.argv[5]: raise SystemExit('destination changed outside transaction')\n"
                "  os.unlink(active)\n"
                " os.replace(backup,active)\n"
                "else:\n"
                " if os.path.lexists(active):\n"
                "  if digest(active)!=expected: raise SystemExit('destination changed outside transaction')\n"
                "  os.unlink(active)\n"
            )
            operation = next((op for op in operations
                              if op.get("destination_path") == active_path), {})
            previous_hash = operation.get("previous_sha256", "")
            new_hash = operation.get("new_sha256", "") or expected_hash
            if backup_path and not previous_hash:
                rollback_failures.append(
                    f"rollback refused {active_path}: no recorded backup fingerprint")
                return False
            if backup_path:
                args = ["sudo", "python3", "-c", check_script, active_path,
                        backup_path, stage_tag, previous_hash, new_hash]
            else:
                args = ["sudo", "python3", "-c", check_script, active_path,
                        "", stage_tag, expected_hash, new_hash]
            ok, _out, err = run(args)
            if not ok:
                rollback_failures.append(
                    f"rollback refused or failed for {active_path}: {err or 'ownership check failed'}")
            return ok

        def rollback_owned_directory(active_path, backup_path):
            """Restore a transaction backup without recursively deleting unknown files."""
            expected_backup = active_path + ".old-" + stage_tag
            quarantine = active_path + ".nexis-rollback-review-" + stage_tag
            script = (
                "import os,stat,sys\n"
                "active,backup,expected,quarantine=sys.argv[1:]\n"
                "if backup and backup!=expected: raise SystemExit('backup path is outside transaction manifest')\n"
                "if backup:\n"
                " bs=os.lstat(backup)\n"
                " if not stat.S_ISDIR(bs.st_mode): raise SystemExit('backup is not a real directory')\n"
                "if os.path.lexists(active):\n"
                " st=os.lstat(active)\n"
                " if not stat.S_ISDIR(st.st_mode): raise SystemExit('destination type changed')\n"
                " if os.path.lexists(quarantine): raise SystemExit('review path already exists')\n"
                " os.replace(active,quarantine)\n"
                "if backup:\n"
                " os.replace(backup,active)\n"
                " restored=os.lstat(active)\n"
                " if not stat.S_ISDIR(restored.st_mode) or os.path.islink(active): raise SystemExit('restored destination verification failed')\n"
                " if os.path.lexists(backup): raise SystemExit('backup remains after restoration')\n"
                "elif os.path.lexists(quarantine):\n"
                " restored=os.lstat(quarantine)\n"
                " if not stat.S_ISDIR(restored.st_mode) or os.path.islink(quarantine): raise SystemExit('quarantine verification failed')\n"
            )
            ok, _out, err = run(["sudo", "python3", "-c", script,
                                 active_path, backup_path, expected_backup, quarantine])
            if not ok:
                rollback_failures.append(
                    f"rollback refused or failed for directory {active_path}: {err or 'ownership check failed'}")
            return ok

        def quarantine_local_core():
            """Keep unexpected local Core contents intact during rollback."""
            nonlocal local_core_touched
            if not local_core_touched:
                return True
            if not os.path.lexists(local_core):
                local_core_touched = False
                return True
            try:
                if not os.path.isdir(local_core) or os.path.islink(local_core):
                    raise OSError("destination is not a real directory")
                quarantine = local_core + ".nexis-rollback-review-" + stage_tag
                if os.path.lexists(quarantine):
                    raise OSError("review path already exists")
                os.replace(local_core, quarantine)
                local_core_touched = False
                return True
            except OSError as exc:
                rollback_failures.append(
                    f"rollback refused or failed for local Core {local_core}: {exc}")
                return False

        def restore_local_core_backup():
            """Restore the prior local Core and verify the path and backup state."""
            nonlocal local_core_replaced, local_core_touched
            if not local_core_replaced:
                return True
            try:
                if os.path.lexists(local_core):
                    raise OSError("Recovery destination still exists after quarantine")
                if (not os.path.isdir(local_core_backup)
                        or os.path.islink(local_core_backup)):
                    raise OSError("transaction backup is not a real directory")
                os.replace(local_core_backup, local_core)
                if (not os.path.isdir(local_core) or os.path.islink(local_core)
                        or os.path.lexists(local_core_backup)):
                    raise OSError("restored local Core did not pass verification")
                local_core_replaced = False
                local_core_touched = False
                return True
            except OSError as exc:
                rollback_failures.append(
                    f"could not restore local Core backup {local_core_backup}: {exc}")
                return False

        def cleanup_verified_file_backup(active_path, backup_path):
            operation = next((op for op in operations
                              if op.get("destination_path") == active_path), {})
            expected = operation.get("previous_sha256", "")
            if not expected or not re.fullmatch(r"[0-9a-f]{64}", expected):
                return False
            script = (
                "import hashlib,os,stat,sys\n"
                "active,backup,tag,expected=sys.argv[1:]\n"
                "if backup!=active+'.nexis-backup-'+tag: raise SystemExit('backup path mismatch')\n"
                "st=os.lstat(backup)\n"
                "if not stat.S_ISREG(st.st_mode): raise SystemExit('backup is not a regular file')\n"
                "h=hashlib.sha256()\n"
                "with open(backup,'rb') as f:\n"
                " for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)\n"
                "if h.hexdigest()!=expected: raise SystemExit('backup integrity mismatch')\n"
                "os.unlink(backup)\n"
            )
            ok, _, _ = run(["sudo", "python3", "-c", script, active_path,
                            backup_path, stage_tag, expected])
            return ok

        def preserve_file(path):
            if (not isinstance(path, str) or not os.path.isabs(path)
                    or ".." in Path(path).parts):
                return False, "Destination must be a normalized absolute path"
            if run(["sudo", "test", "-L", path])[0]:
                return False, f"Refusing to replace unexpected symlink: {path}"
            exists = run(["sudo", "test", "-e", path])[0]
            if not exists:
                if path not in new_files:
                    new_files.append(path)
                return True, ""
            if not run(["sudo", "test", "-f", path])[0]:
                return False, f"Refusing to replace non-regular file: {path}"
            backup_path = f"{path}.nexis-backup-{stage_tag}"
            if run(["sudo", "test", "-e", backup_path])[0] or run(
                    ["sudo", "test", "-L", backup_path])[0]:
                return False, f"Transaction backup path already exists: {backup_path}"
            ok, _, err = run(["sudo", "cp", "-a", path, backup_path])
            if ok:
                file_backups.append((path, backup_path))
            return ok, err

        def detect_efi_mount():
            if efi_override:
                return efi_override if os.path.ismount(efi_override) else None
            return self._detect_recovery_efi_mount()

        def validate_efi_target(mountpoint, source_tree=None):
            """Revalidate the mounted ESP, path chain, and write capacity at use time."""
            if not mountpoint or not os.path.ismount(mountpoint):
                return False, "EFI path is not an active mountpoint"
            mount_ok, mount_info, mount_err = run([
                "findmnt", "-n", "-o", "TARGET,FSTYPE,OPTIONS", "--target", mountpoint], timeout=10)
            fields = mount_info.split()
            if not mount_ok or len(fields) < 3:
                return False, mount_err or "could not identify EFI filesystem"
            target, fstype, options = fields[0], fields[1].lower(), fields[2].split(",")
            if os.path.realpath(target) != os.path.realpath(mountpoint):
                return False, f"EFI path resolves to a different mount ({target})"
            if fstype not in {"vfat", "fat", "msdos"}:
                return False, f"EFI filesystem type is {fstype}; expected FAT"
            if "ro" in options:
                return False, "EFI filesystem is mounted read-only"
            efi_root = os.path.join(mountpoint, "EFI")
            path_script = (
                "import os,stat,sys\n"
                "mount,root=sys.argv[1:]\n"
                "if not os.path.ismount(mount): raise SystemExit('mountpoint changed')\n"
                "if os.path.commonpath((os.path.realpath(root),os.path.realpath(mount)))!=os.path.realpath(mount): raise SystemExit('EFI path escaped mountpoint')\n"
                "cur=mount\n"
                "for part in ('EFI','nexis'):\n"
                " cur=os.path.join(cur,part)\n"
                " try: st=os.lstat(cur)\n"
                " except FileNotFoundError: continue\n"
                " if not stat.S_ISDIR(st.st_mode): raise SystemExit('unexpected EFI path type: '+cur)\n"
            )
            path_ok, _, path_err = run([
                "sudo", "python3", "-c", path_script, mountpoint, efi_root], timeout=10)
            if not path_ok:
                return False, path_err or "unsafe EFI destination path"
            if source_tree:
                size_ok, size_text, size_err = run(["du", "-sb", source_tree], timeout=15)
                free_ok, free_text, free_err = run([
                    "sudo", "df", "--output=avail", "-B1", mountpoint], timeout=15)
                try:
                    required = int(size_text.split()[0]) + 8 * 1024 * 1024
                    available = int(free_text.strip().splitlines()[-1]) if free_ok else 0
                except (ValueError, IndexError):
                    return False, size_err or free_err or "could not verify EFI free space"
                if not size_ok or available < required:
                    return False, (f"EFI has {available} bytes available; "
                                   f"{required} bytes are required")
            return True, ""

        def verify_tree_copy(source_tree, destination_tree):
            """Compare file names and SHA-256 contents without relying on FAT metadata."""
            script = (
                "import hashlib,os,stat,sys\n"
                "src,dst=sys.argv[1:]\n"
                "def manifest(root):\n"
                " out={}\n"
                " for base,dirs,files in os.walk(root,followlinks=False):\n"
                "  for name in list(dirs):\n"
                "   p=os.path.join(base,name)\n"
                "   if not stat.S_ISDIR(os.lstat(p).st_mode): raise RuntimeError('unexpected directory entry: '+p)\n"
                "  for name in files:\n"
                "   p=os.path.join(base,name)\n"
                "   if not stat.S_ISREG(os.lstat(p).st_mode): raise RuntimeError('unexpected file entry: '+p)\n"
                "   h=hashlib.sha256()\n"
                "   with open(p,'rb') as f:\n"
                "    for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)\n"
                "   out[os.path.relpath(p,root)]=h.hexdigest()\n"
                " return out\n"
                "if manifest(src)!=manifest(dst): raise SystemExit('EFI copy contents differ from source')\n"
            )
            return run(["sudo", "python3", "-c", script,
                        source_tree, destination_tree], timeout=120)

        def extract_recovery_archive(destination):
            """Extract only relative members from the verified bundled archive."""
            with zipfile.ZipFile(io.BytesIO(_NEXIS_CORE_ZIP)) as archive:
                _validate_nexis_core_archive(archive)
                archive.extractall(destination)

        def write_privileged(path, content, mode="0644"):
            staged_path = f"{path}.nexis-tmp-{stage_tag}-{uuid.uuid4().hex}"
            temp_path = None
            try:
                if (not isinstance(path, str) or not os.path.isabs(path)
                        or ".." in Path(path).parts):
                    return False, "", "Destination must be a normalized absolute path"
                path_check = (
                    "import os,stat,sys\n"
                    "p=os.path.normpath(sys.argv[1]); cur='/'\n"
                    "for part in p.strip('/').split('/')[:-1]:\n"
                    " cur=os.path.join(cur,part)\n"
                    " try: mode=os.lstat(cur).st_mode\n"
                    " except FileNotFoundError: continue\n"
                    " if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):\n"
                    "  raise SystemExit('unsafe destination parent: '+cur)\n"
                )
                parent_ok, _, parent_err = run([
                    "sudo", "python3", "-c", path_check, path])
                if not parent_ok:
                    return False, "", parent_err or "Unsafe destination parent"
                if run(["sudo", "test", "-L", path])[0]:
                    return False, "", f"Refusing to replace unexpected symlink: {path}"
                import hashlib, time
                previous_hash = ""
                if run(["sudo", "test", "-e", path])[0]:
                    hash_ok, previous_hash, hash_err = run([
                        "sudo", "python3", "-c",
                        "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())",
                        path])
                    if not hash_ok:
                        return False, "", f"Could not fingerprint existing file {path}: {hash_err}"
                    previous_hash = previous_hash.strip()
                operation = {
                    "operation_id": uuid.uuid4().hex,
                    "source_path": "",
                    "destination_path": path,
                    "backup_path": (f"{path}.nexis-backup-{stage_tag}"
                                    if previous_hash else ""),
                    "file_type": "regular",
                    "previous_sha256": previous_hash,
                    "new_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                    "state": "PREPARED",
                    "error": "",
                    "timestamp": time.time(),
                }
                operations.append(operation)
                journal_ok, _, journal_err = sync_journal("in-progress")
                if not journal_ok:
                    operations.remove(operation)
                    return False, "", f"Could not journal file operation: {journal_err}"
                backup_ok, backup_err = preserve_file(path)
                if not backup_ok:
                    operation["state"] = "ROLLBACK_FAILED"
                    operation["error"] = backup_err
                    operation["timestamp"] = time.time()
                    sync_journal("in-progress")
                    return False, "", f"Could not preserve existing {path}: {backup_err}"
                operation["state"] = "BACKUP_CREATED"
                operation["timestamp"] = time.time()
                journal_ok, _, journal_err = sync_journal("in-progress")
                if not journal_ok:
                    operation["error"] = f"Journal update failed after backup: {journal_err}"
                    return False, "", operation["error"]
                parent_created, _, parent_err = run([
                    "sudo", "install", "-d", "--", os.path.dirname(path)])
                if not parent_created:
                    return False, "", f"Could not prepare destination directory: {parent_err}"
                fd, temp_path = tempfile.mkstemp(prefix="nexis-recovery-")
                operation["source_path"] = temp_path
                os.fchmod(fd, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as output:
                    output.write(content)
                import hashlib
                expected_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
                # O_EXCL in a transaction-unique, adjacent path prevents
                # clobbering an unrelated file or following a planted symlink.
                stage_script = (
                    "import os,shutil,sys\n"
                    "src,dst,mode=sys.argv[1:]\n"
                    "fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,int(mode,8))\n"
                    "try:\n"
                    " with open(src,'rb') as source, os.fdopen(fd,'wb') as target:\n"
                    "  shutil.copyfileobj(source,target); target.flush(); os.fsync(target.fileno())\n"
                    "  os.fchmod(target.fileno(),int(mode,8))\n"
                    "except BaseException:\n"
                    " try: os.unlink(dst)\n"
                    " except OSError: pass\n"
                    " raise\n"
                )
                staged_ok, _, err = run([
                    "sudo", "python3", "-c", stage_script,
                    temp_path, staged_path, mode])
                if not staged_ok:
                    operation["error"] = f"Staging failed: {err}"
                    operation["timestamp"] = time.time()
                    sync_journal("in-progress")
                    return False, "", err
                hash_script = "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())"
                hash_ok, staged_hash, err = run([
                    "sudo", "python3", "-c", hash_script, staged_path])
                if not hash_ok or staged_hash.strip() != expected_hash:
                    run(["sudo", "rm", "-f", staged_path])
                    operation["error"] = f"Staged hash mismatch: {err or staged_path}"
                    operation["timestamp"] = time.time()
                    sync_journal("in-progress")
                    return False, "", f"Staged file verification failed: {err or staged_path}"
                moved, out, err = run(["sudo", "mv", "-f", staged_path, path])
                if not moved:
                    run(["sudo", "rm", "-f", staged_path])
                    operation["error"] = f"Replacement failed: {err}"
                    operation["timestamp"] = time.time()
                    sync_journal("in-progress")
                    return False, out, err
                operation["state"] = "CHANGE_APPLIED"
                operation["timestamp"] = time.time()
                journal_ok, _, journal_err = sync_journal("in-progress")
                if not journal_ok:
                    operation["error"] = f"Journal update failed after replacement: {journal_err}"
                    return False, out, operation["error"]
                final_ok, final_hash, verify_err = run([
                    "sudo", "python3", "-c", hash_script, path])
                if not final_ok or final_hash.strip() != expected_hash:
                    operation["error"] = f"Installed hash mismatch: {verify_err or path}"
                    operation["timestamp"] = time.time()
                    sync_journal("in-progress")
                    return False, out, f"Installed file verification failed: {verify_err or path}"
                operation["state"] = "VERIFIED"
                operation["timestamp"] = time.time()
                journal_ok, _, journal_err = sync_journal("in-progress")
                if not journal_ok:
                    operation["error"] = f"Journal update failed after verification: {journal_err}"
                    return False, out, operation["error"]
                return moved, out, err
            finally:
                if temp_path:
                    try:
                        os.unlink(temp_path)
                    except OSError:
                        pass

        def sync_journal(state):
            """Persist enough state to diagnose/repair an interrupted install."""
            import time
            journal = {
                "version": 2, "transaction_id": stage_tag,
                "state": state, "stage_tag": stage_tag,
                "timestamp": time.time(), "operations": operations,
                "completed_steps": completed_steps,
                "file_backups": file_backups,
                "directory_backups": directory_backups,
                "new_files": new_files,
            }
            fd, temporary = tempfile.mkstemp(prefix="nexis-journal-")
            try:
                os.fchmod(fd, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as output:
                    output.write(json.dumps(journal) + "\n")
                    output.flush()
                    os.fsync(output.fileno())
                staging = journal_path + f".new-{stage_tag}"
                ok, out, err = run([
                    "sudo", "install", "-D", "-m", "0600", temporary, staging])
                if ok:
                    ok, out, err = run(["sudo", "mv", "-f", staging, journal_path])
                if ok:
                    sync_ok, _, sync_err = run([
                        "sudo", "python3", "-c",
                        "import os,sys; fd=os.open(os.path.dirname(sys.argv[1]) or '/',os.O_RDONLY); os.fsync(fd); os.close(fd)",
                        journal_path])
                    if not sync_ok:
                        return False, out, sync_err or "could not sync journal directory"
                return ok, out, err
            finally:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass

        # Use one root-managed lock inode shared by every Nexis user/process.
        # Never unlink the lock file: flock ownership belongs to the open file
        # description, and removing/recreating its path could split lock users.
        lock_path = "/run/lock/nexis/recovery-install.lock"
        prepare_lock = (
            "import os,stat,sys\n"
            "base='/run/lock/nexis'; path=base+'/recovery-install.lock'\n"
            "os.makedirs(base,mode=0o755,exist_ok=True)\n"
            "st=os.lstat(base)\n"
            "if not stat.S_ISDIR(st.st_mode) or st.st_uid!=0 or (st.st_mode&0o022):\n"
            " raise SystemExit('unsafe Recovery lock directory')\n"
            "flags=os.O_CREAT|os.O_RDWR|getattr(os,'O_NOFOLLOW',0)\n"
            "fd=os.open(path,flags,0o666)\n"
            "try:\n"
            " st=os.fstat(fd)\n"
            " if not stat.S_ISREG(st.st_mode) or st.st_uid!=0:\n"
            "  raise SystemExit('unsafe Recovery lock file')\n"
            " os.fchmod(fd,0o666)\n"
            "finally: os.close(fd)\n"
        )
        lock_ready, _, lock_err = run(["sudo", "python3", "-c", prepare_lock], timeout=15)
        lock_file = None
        lock_busy = False
        if lock_ready:
            try:
                import fcntl
                lock_file = open(lock_path, "r+")
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                lock_busy = True
                if lock_file is not None:
                    lock_file.close()
                    lock_file = None
                lock_err = str(exc)
                lock_ready = False
            except OSError as exc:
                if lock_file is not None:
                    lock_file.close()
                    lock_file = None
                lock_err = str(exc)
                lock_ready = False
        if not lock_ready:
            message = ("Another Nexis Recovery installation is already running. "
                       "This attempt made no changes; wait for it to finish before retrying."
                       if lock_busy else "Could not acquire the Recovery installation lock.")
            status(message)
            def finish_lock_failure():
                self._operation_manager.finish(operation_id, False)
                if self._active_operation_id == operation_id:
                    self._active_operation_id = None
                self._running = False
                self._recovery_status_lbl.set_label(message + (f"\n{lock_err}" if lock_err else ""))
                self._recovery_install_summary_lbl.set_label("Installation did not start; no files were changed.")
                self._recovery_close_btn.set_label("Close")
                self._recovery_close_btn.set_sensitive(True)
                self._recovery_progress.set_text("Stopped")
                self._recovery_progress_label.set_label("Download / installation progress: stopped")
                return GLib.SOURCE_REMOVE
            GLib.idle_add(finish_lock_failure)
            return

        # A pre-existing journal means the prior process was interrupted. Do
        # not overwrite the evidence or compound an incomplete transaction.
        stale, _, _ = run(["sudo", "test", "-e", journal_path])
        if stale:
            read_ok, raw_journal, read_err = run(["sudo", "cat", journal_path])
            details = "Journal could not be read; do not retry until it is inspected manually."
            if read_ok:
                try:
                    old_journal = json.loads(raw_journal)
                    valid_states = {
                        "PREPARED", "BACKUP_CREATED", "CHANGE_APPLIED", "VERIFIED",
                        "COMMITTED", "ROLLBACK_STARTED", "ROLLBACK_COMPLETED", "ROLLBACK_FAILED",
                    }
                    old_ops = old_journal.get("operations", [])
                    valid = (isinstance(old_journal, dict)
                             and old_journal.get("version") in (1, 2)
                             and isinstance(old_journal.get("stage_tag"), str)
                             and isinstance(old_ops, list))
                    for op in old_ops:
                        valid = valid and isinstance(op, dict) and op.get("state") in valid_states
                        for key in ("destination_path", "backup_path"):
                            value = op.get(key, "")
                            if value:
                                valid = valid and isinstance(value, str) and os.path.isabs(value) and ".." not in Path(value).parts
                    if valid:
                        inspected = []
                        for op in old_ops[:8]:
                            destination = op.get("destination_path", "")
                            backup = op.get("backup_path", "")
                            def inspect_hash(candidate):
                                if (not candidate or not isinstance(candidate, str)
                                        or not os.path.isabs(candidate)
                                        or ".." in Path(candidate).parts):
                                    return "invalid-path"
                                if run(["sudo", "test", "-L", candidate])[0]:
                                    return "symlink"
                                if not run(["sudo", "test", "-f", candidate])[0]:
                                    return "absent"
                                hash_ok, digest, _ = run([
                                    "sudo", "python3", "-c",
                                    "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())",
                                    candidate])
                                return digest.strip() if hash_ok else "unreadable"
                            current_hash = inspect_hash(destination)
                            backup_hash = inspect_hash(backup) if backup else "absent"
                            if current_hash == op.get("new_sha256") and current_hash not in ("", "absent"):
                                actual = "new content is present"
                            elif current_hash == op.get("previous_sha256") and current_hash not in ("", "absent"):
                                actual = "previous content is still present"
                            elif current_hash == "absent" and backup_hash == op.get("previous_sha256") and backup_hash:
                                actual = "destination absent; matching backup is present"
                            elif not op.get("previous_sha256") and current_hash == "absent":
                                actual = "new destination is absent"
                            else:
                                actual = f"ambiguous (destination={current_hash}, backup={backup_hash})"
                            inspected.append(
                                f"{destination}: journal={op.get('state')}, filesystem={actual}")
                        states = "; ".join(inspected) or "no file operations recorded"
                        details = (f"Recorded transaction {old_journal.get('transaction_id', old_journal.get('stage_tag'))}; "
                                   f"state={old_journal.get('state','unknown')}; operations: {states}. "
                                   "Inspection is read-only; no automatic rollback was attempted. "
                                   "Review the transaction before retrying.")
                    else:
                        details = "The prior install Journal failed validation; manual review is required."
                except (ValueError, TypeError, AttributeError) as exc:
                    details = f"The prior install Journal is malformed ({exc}); manual review is required."
            else:
                details = f"Journal read failed: {read_err or 'unknown error'}"
            status("A previous Recovery install was interrupted. " + details)
            errors.append("an interrupted-install journal exists; " + details)
            # This invocation made no changes; never run the ordinary rollback
            # against an unknown interrupted transaction.
            preexisting_install = True
            system_core_preexisting = True
            efi_core_preexisting = True
        else:
            created, _, journal_err = run([
                "sudo", "install", "-d", "-m", "0700", "/var/lib/nexis-recovery"])
            if not created or not sync_journal("in-progress")[0]:
                errors.append(f"could not create install journal: {journal_err or 'write failed'}")

        def recovery_kernel_paths():
            inventory = self._recovery_kernel_inventory(loader)
            selected = inventory.get("selected")
            if not selected:
                candidates = ", ".join(
                    f"{item['kernel']} ({item['package'] or 'unknown package'}"
                    f"{' , EAC' if item['eac'] else ''})"
                    for item in inventory.get("candidates", [])) or "none"
                status(f"Cannot select a Recovery kernel: {inventory['reason']}. Candidates: {candidates}")
                return None
            kernel = selected["kernel"]
            initramfs = selected["initramfs"]
            if not run(["sudo", "test", "-s", str(kernel)])[0]:
                verification_status["KERNEL_VALIDATED"] = "FAILED"
                status(f"Selected kernel is missing or empty: {kernel}")
                return None
            verification_status["KERNEL_VALIDATED"] = "VERIFIED"
            if not run(["sudo", "test", "-s", str(initramfs)])[0]:
                verification_status["INITRAMFS_VALIDATED"] = "FAILED"
                status(f"Selected kernel initramfs is missing or empty: {initramfs}")
                return None
            verification_status["INITRAMFS_VALIDATED"] = "VERIFIED"
            kernel_ok, kernel_uuid, _ = run(
                ["sudo", "findmnt", "-n", "-o", "UUID", "--target", str(kernel)])
            mount_ok, kernel_mount, _ = run(
                ["sudo", "findmnt", "-n", "-o", "TARGET", "--target", str(kernel)])
            init_ok, init_uuid, _ = run(
                ["sudo", "findmnt", "-n", "-o", "UUID", "--target", str(initramfs)])
            init_mount_ok, init_mount, _ = run(
                ["sudo", "findmnt", "-n", "-o", "TARGET", "--target", str(initramfs)])
            if not all((kernel_ok, mount_ok, init_ok, init_mount_ok,
                        kernel_uuid.strip(), init_uuid.strip())):
                return None
            kernel_mountpoint = kernel_mount.strip()
            init_mountpoint = init_mount.strip()
            kernel_rel = os.path.relpath(kernel, kernel_mountpoint)
            init_rel = os.path.relpath(initramfs, init_mountpoint)
            if any(path == ".." or path.startswith("../") for path in
                   (kernel_rel, init_rel)):
                return None

            def fs_info(target):
                """(filesystem type, btrfs subvolume prefix like '/@' or '')."""
                found, text, _ = run(["sudo", "findmnt", "-n", "-o", "FSTYPE,FSROOT",
                                      "--target", str(target)])
                parts = text.split(None, 1) if found else []
                fstype = parts[0].lower() if parts else ""
                fsroot = parts[1].strip() if len(parts) > 1 else "/"
                prefix = (fsroot.rstrip("/")
                          if fstype == "btrfs" and fsroot not in ("", "/") else "")
                return fstype, prefix
            kernel_fstype, kernel_prefix = fs_info(kernel)
            init_fstype, init_prefix = fs_info(initramfs)
            return {
                "kernel_fstype": kernel_fstype, "kernel_fsprefix": kernel_prefix,
                "init_fstype": init_fstype, "init_fsprefix": init_prefix,
                "kernel": kernel,
                "initramfs": initramfs,
                "kernel_uuid": kernel_uuid.strip(),
                "kernel_mount": kernel_mountpoint,
                "kernel_rel": kernel_rel,
                "init_uuid": init_uuid.strip(),
                "init_mount": init_mountpoint,
                "init_rel": init_rel,
                "kernel_package": selected["package"],
                "kernel_release": selected["kernel_release"],
                "kernel_is_eac": selected["eac"],
            }

        def recovery_cmdline(target_loader=None):
            ok, root_uuid, _ = run(["findmnt", "-n", "-o", "UUID", "/"])
            if not ok or not root_uuid.strip():
                return None
            try:
                args = shlex.split(Path("/proc/cmdline").read_text().strip())
            except (OSError, ValueError):
                args = []
            return self._build_recovery_cmdline(args, root_uuid.strip(), target_loader)

        def detect_bootloader():
            if boot_override:
                if boot_override == "limine":
                    return "limine", next((p for p in (
                        os.path.join(efi_mount or "", "EFI", "LIMINE", "limine.conf"),
                        "/boot/limine.conf", "/boot/limine/limine.conf",
                        "/limine/limine.conf", "/limine.conf")
                        if p and run(["sudo", "test", "-r", p])[0]), None)
                if boot_override == "grub":
                    return "grub", next((p for p in ("/boot/grub/grub.cfg", "/boot/grub2/grub.cfg")
                        if run(["sudo", "test", "-r", p])[0]), None)
                if boot_override == "systemd-boot":
                    return "systemd-boot", None
            bootctl_ok, bootctl_status, _ = run(["bootctl", "status"], timeout=10)
            active_systemd = (bootctl_ok and "current boot loader" in bootctl_status.lower()
                              and "systemd-boot" in bootctl_status.lower())
            efi_ok, efi_status, _ = run(["efibootmgr", "-v"], timeout=10)
            current = re.search(r"(?im)^BootCurrent:\s*([0-9a-f]+)", efi_status) if efi_ok else None
            active_line = next((line.lower() for line in efi_status.splitlines()
                                if current and re.match(
                                    rf"(?i)^Boot{current.group(1)}\*?\s", line)), "")
            limine_configs = []
            if efi_mount:
                limine_configs.extend((
                    os.path.join(efi_mount, "EFI", "LIMINE", "limine.conf"),
                    os.path.join(efi_mount, "EFI", "limine", "limine.conf"),
                    os.path.join(efi_mount, "EFI", "BOOT", "limine.conf"),
                ))
            limine_configs.extend(("/boot/limine/limine.conf", "/boot/limine.conf",
                                   "/limine/limine.conf", "/limine.conf"))
            limine_config = None
            for candidate in limine_configs:
                try:
                    content = Path(candidate).read_text(encoding="utf-8", errors="replace").lower()
                except OSError:
                    try:
                        env = os.environ.copy()
                        env["SUDO_ASKPASS"] = self._sudo_askpass_path
                        env["NEXIS_SUDO_ASKPASS_SOCKET"] = self._sudo_askpass_socket
                        result = subprocess.run(
                            ["sudo", "-A", "cat", str(candidate)], capture_output=True,
                            text=True, timeout=10, env=env)
                        if result.returncode:
                            continue
                        content = result.stdout.lower()
                    except (OSError, subprocess.TimeoutExpired):
                        continue
                if "protocol: linux" in content and "path:" in content:
                    limine_config = candidate
                    break
            limine_binaries = []
            if efi_mount:
                limine_binaries.extend((
                    os.path.join(efi_mount, "EFI", "LIMINE", "LIMINE_X64.EFI"),
                    os.path.join(efi_mount, "EFI", "limine", "BOOTX64.EFI"),
                    os.path.join(efi_mount, "EFI", "BOOT", "BOOTX64.EFI"),
                ))
            limine_present = bool(limine_config and (
                any(os.path.isfile(p) for p in limine_binaries)
                or shutil.which("limine-install") or shutil.which("limine-deploy")))
            systemd_configs = []
            if efi_mount:
                systemd_configs.append(os.path.join(efi_mount, "loader", "loader.conf"))
            systemd_configs.append("/boot/loader/loader.conf")
            systemd_present = any(os.path.isfile(p) for p in systemd_configs)
            grub_configs = ("/boot/grub/grub.cfg", "/boot/grub2/grub.cfg")
            grub_config = next((p for p in grub_configs if run(["sudo", "test", "-r", p])[0]), None)

            if active_systemd:
                return "systemd-boot", None
            if "limine" in active_line and efi_mount and limine_config:
                return "limine", limine_config
            if "grub" in active_line and efi_mount and grub_config:
                return "grub", grub_config
            if any(token in active_line for token in ("systemd", "linux boot manager")) and efi_mount:
                return "systemd-boot", None

            candidates = []
            if limine_present:
                candidates.append(("limine", limine_config))
            if systemd_present:
                candidates.append(("systemd-boot", None))
            if grub_config:
                candidates.append(("grub", grub_config))
            return candidates[0] if len(candidates) == 1 else (None, None)

        def record_completed_step(step_id):
            """Describe only locations that have completed successfully."""
            completed_steps.append(step_id)
            journal_ok, _, journal_err = sync_journal("in-progress")
            if not journal_ok:
                errors.append(f"could not update install journal: {journal_err or 'write failed'}")
            if step_id == "install_pydantic":
                if recovery_python != "/usr/bin/python3":
                    record_install("Python dependency: Pydantic virtual environment",
                                   "/usr/lib/nexis/venv/")
                else:
                    record_install("Python dependency: python-pydantic package",
                                   "System Python packages (managed by pacman)")
            elif step_id == "install_nexis_core":
                record_install("Staged Nexis recovery engine",
                               os.path.join(nexis_dir, "nexis-core/"))
            elif step_id == "create_efi_dir" and efi_dir:
                record_install("EFI Recovery directory", efi_dir + "/")
            elif step_id == "copy_nexis_efi" and efi_dir:
                record_install("EFI copy of the Nexis recovery engine",
                               os.path.join(efi_dir, "nexis-core/"))
            elif step_id == "install_systemd_svc":
                record_install("Root-owned Nexis recovery engine",
                               "/usr/lib/nexis/nexis-core/")
                for service in (
                    "nexis-recovery.service",
                    "nexis-recovery-tty.service",
                    "nexis-recovery-boot-failure.service",
                    "nexis-plasma-watch.service",
                    "nexis-plasma-recovery.service",
                ):
                    record_install("Systemd Recovery service",
                                   f"/usr/lib/systemd/system/{service}")
                record_install("Recovery logs and state directories",
                               "/var/log/nexis-recovery/  •  /var/lib/nexis-recovery/")
            elif step_id == "enable_systemd_svc":
                record_install("Enabled Recovery services",
                               "nexis-recovery.service  •  nexis-recovery-tty.service  •  nexis-plasma-watch.service")
            elif step_id == "register_efi_entry" and boot_entry_path:
                record_install(f"Nexis Recovery entry for {loader}", boot_entry_path)
                if loader == "grub" and grub_config_path:
                    record_install("Regenerated GRUB configuration", grub_config_path)
            elif step_id == "write_manifest":
                record_install("Recovery installation manifest",
                               "/usr/lib/nexis/recovery-install.json")

        for i, (step_id, _) in enumerate(steps):
            if errors:
                step_state(step_id, "err")
                status("Skipped because an earlier install step failed")
                progress(i + 1)
                continue
            step_state(step_id, "run")
            status(f"{step_id.replace('_', ' ')}…")
            ok = False
            err = ""

            try:
                # ── 1. pydantic ───────────────────────────────────────────
                if step_id == "install_pydantic":
                    # Try pacman first (cleanest on Arch — no conflicts with system packages)
                    ok, _, _ = run(["sudo", "pacman", "-S", "--needed",
                                    "--noconfirm", "python-pydantic"], timeout=120)
                    if not ok:
                        # Keep the fallback runtime in the root-owned install,
                        # where both systemd services can use it.
                        venv_dir = "/usr/lib/nexis/venv"
                        venv_existed = run(["sudo", "test", "-d", venv_dir])[0]
                        parent_ok, _, parent_err = run(
                            ["sudo", "install", "-d", "-m", "0755", "/usr/lib/nexis"])
                        if parent_ok and not system_nexis_dir_preexisting:
                            system_nexis_dir_created = True
                        venv_ok, _, venv_err = (run(
                            ["sudo", "/usr/bin/python3", "-m", "venv", venv_dir], timeout=60)
                            if parent_ok else (False, "", parent_err))
                        if venv_ok and not venv_existed:
                            venv_created = True
                        recovery_python = os.path.join(venv_dir, "bin", "python")
                        if venv_ok:
                            ok, _, err = run(
                                ["sudo", recovery_python, "-m", "pip", "install", "pydantic", "-q"],
                                timeout=180)
                        else:
                            ok, err = False, venv_err
                    if not ok:
                        status(f"Could not install pydantic: {err or 'package install failed'}")

                # ── 2. nexis-core → ~/.local/share/nexis/ ─────────────────
                elif step_id == "install_nexis_core":
                    # Use the embedded zip — no external file or internet needed
                    import zipfile, io
                    os.makedirs(nexis_dir, exist_ok=True)
                    if not nexis_dir_preexisting:
                        nexis_dir_created = True
                    try:
                        # Preserve an existing local staging copy until the
                        # complete Recovery install succeeds.  A later error
                        # must never leave it half-replaced or stranded.
                        local_core_preexisting = os.path.lexists(local_core)
                        if local_core_preexisting:
                            _validate_recovery_local_core_destination(local_core)
                            if os.path.lexists(local_core_backup):
                                raise FileExistsError(
                                    f"transaction backup path already exists: {local_core_backup}")
                            os.replace(local_core, local_core_backup)
                            local_core_replaced = True
                        # From this point onward extraction may create or
                        # modify the active local Core destination.
                        local_core_touched = True
                        extract_recovery_archive(nexis_dir)
                        ok = os.path.isfile(
                            os.path.join(local_core, "nexis", "cli.py"))
                        if not ok:
                            status("Embedded nexis-core package is incomplete")
                    except Exception as exc:
                        quarantine_local_core()
                        restore_local_core_backup()
                        status(f"Extraction failed: {exc}")
                        ok = False

                # ── 3. Find and prepare the mounted EFI System Partition ──
                elif step_id == "create_efi_dir":
                    efi_mount = detect_efi_mount()
                    if not efi_mount:
                        status("EFI partition is not mounted; trying configured EFI mount points…")
                        for candidate in ("/efi", "/boot/efi", "/boot"):
                            run(["sudo", "mount", candidate], timeout=15)
                            efi_mount = detect_efi_mount()
                            if efi_mount:
                                break
                    if efi_mount:
                        efi_dir = os.path.join(efi_mount, "EFI", "nexis")
                        ok, err = validate_efi_target(efi_mount)
                        efi_dir_existed = run(["sudo", "test", "-d", efi_dir])[0] if ok else False
                        if ok:
                            ok, _, err = run(["sudo", "mkdir", "-p", efi_dir])
                        if ok:
                            ok, err = validate_efi_target(efi_mount)
                        efi_dir_created = ok and not efi_dir_existed
                        if not ok:
                            status(f"Could not prepare {efi_dir}: {err}")
                    else:
                        status("Could not find a mounted FAT EFI partition at /efi, /boot/efi, or /boot")
                        ok = False

                # ── 4. Copy nexis-core to EFI partition ───────────────────
                elif step_id == "copy_nexis_efi":
                    # Extract into a private staging directory, never directly
                    # onto EFI.  Reject unsafe member names even though the
                    # embedded archive was verified at startup.
                    import tempfile
                    tmp = tempfile.mkdtemp(prefix="nexis_efi_")
                    os.chmod(tmp, 0o700)
                    try:
                        extract_recovery_archive(tmp)
                        # Find the extracted nexis-core folder
                        extracted = os.path.join(tmp, "nexis-core")
                        if not os.path.exists(extracted):
                            # Try first subdirectory
                            subdirs = [d for d in os.listdir(tmp)
                                       if os.path.isdir(os.path.join(tmp, d))]
                            extracted = os.path.join(tmp, subdirs[0]) if subdirs else tmp
                        efi_core = os.path.join(efi_dir, "nexis-core")
                        staged_core = efi_core + f".new-{stage_tag}"
                        backup_core = efi_core + f".old-{stage_tag}"
                        ok, err = validate_efi_target(efi_mount, extracted)
                        collision = any(run(["sudo", "test", flag, path])[0]
                                        for path in (staged_core, backup_core)
                                        for flag in ("-e", "-L"))
                        if ok and collision:
                            ok, err = False, "transaction staging or backup path already exists"
                        old_exists = (run(["sudo", "test", "-e", efi_core])[0]
                                      or run(["sudo", "test", "-L", efi_core])[0])
                        if old_exists and run(["sudo", "test", "-L", efi_core])[0]:
                            ok, err = False, "refusing to replace an EFI Core symlink"
                        elif old_exists and not run(["sudo", "test", "-d", efi_core])[0]:
                            ok, err = False, "refusing to replace a non-directory EFI Core path"
                        efi_core_preexisting = old_exists
                        if ok:
                            ok, _, err = run(["sudo", "cp", "-r", "--", extracted, staged_core])
                        if ok:
                            ok, _, err = verify_tree_copy(extracted, staged_core)
                        if ok:
                            ok, err = validate_efi_target(efi_mount, extracted)
                        if ok and old_exists:
                            ok, _, err = run(["sudo", "mv", efi_core, backup_core])
                            if ok:
                                directory_backups.append((efi_core, backup_core))
                                journal_ok, _, journal_err = sync_journal("in-progress")
                                if not journal_ok:
                                    ok, err = False, f"could not journal EFI backup: {journal_err}"
                        if ok:
                            ok, _, err = run(["sudo", "mv", staged_core, efi_core])
                        if ok:
                            ok, _, err = verify_tree_copy(extracted, efi_core)
                        # Preserve failed staging data for inspection; do not
                        # assume FAT supports safe recursive cleanup.
                        if not ok:
                            status(f"Could not copy recovery core to EFI: {err}")
                    except Exception as exc:
                        status(f"EFI copy failed: {exc}")
                        ok = False
                    finally:
                        import shutil as _sh
                        _sh.rmtree(tmp, ignore_errors=True)

                # ── 5. Add an entry to the installed bootloader menu ──────
                elif step_id == "register_efi_entry":
                    loader, boot_entry_path = detect_bootloader()
                    kernel_info = recovery_kernel_paths()
                    cmdline = recovery_cmdline(loader)
                    if not loader:
                        status("Could not detect Limine, systemd-boot, or GRUB")
                        ok = False
                    elif not kernel_info or not cmdline:
                        status("Could not locate the installed kernel, initramfs, or root UUID")
                        ok = False
                    else:
                        k = kernel_info
                        if loader == "limine":
                            entry_path = boot_entry_path
                            marker_start = "# NEXIS-RECOVERY-BEGIN"
                            marker_end = "# NEXIS-RECOVERY-END"
                            block = (
                                f"{marker_start}\n"
                                "/Nexis Recovery\n"
                                "    comment: Nexis text-based repair mode\n"
                                "    protocol: linux\n"
                                f"    path: uuid({k['kernel_uuid']}):/{k['kernel_rel']}\n"
                                f"    module_path: uuid({k['init_uuid']}):/{k['init_rel']}\n"
                                f"    cmdline: {cmdline}\n"
                                f"{marker_end}\n"
                            )
                            read_ok, existing, err = run(["sudo", "cat", entry_path])
                            if read_ok:
                                cleaned = re.sub(
                                    rf"(?ms)^{re.escape(marker_start)}\n.*?^{re.escape(marker_end)}\n?",
                                    "", existing)
                                ok, _, err = write_privileged(
                                    entry_path, cleaned.rstrip() + "\n\n" + block)
                            else:
                                ok = False
                            boot_entry_path = entry_path

                        elif loader == "systemd-boot":
                            boot_paths = []
                            for flag in ("--print-boot-path", "--print-esp-path"):
                                path_ok, path, _ = run(["bootctl", flag], timeout=10)
                                if path_ok and path.strip() and os.path.isdir(path.strip()):
                                    boot_paths.append(path.strip())
                            boot_paths.append(efi_mount or "")
                            boot_path = next((p for p in boot_paths if p and
                                os.path.commonpath((os.path.realpath(p),
                                                    os.path.realpath(k["kernel"])))
                                == os.path.realpath(p)), None)
                            if not boot_path:
                                status("systemd-boot's ESP/XBOOTLDR does not contain the installed kernel")
                                ok = False
                            else:
                                kernel_rel = os.path.relpath(k["kernel"], boot_path)
                                init_rel = os.path.relpath(k["initramfs"], boot_path)
                                entry_path = os.path.join(
                                    boot_path, "loader", "entries", "nexis-recovery.conf")
                                content = (
                                    "# NEXIS-RECOVERY-BEGIN\n"
                                    "title Nexis Recovery\n"
                                    f"linux /{kernel_rel}\n"
                                    f"initrd /{init_rel}\n"
                                    f"options {cmdline}\n"
                                )
                                ok, _, err = write_privileged(entry_path, content)
                                boot_entry_path = entry_path

                        elif loader == "grub":
                            custom_path = "/etc/grub.d/40_custom"
                            read_ok, existing, err = run(["sudo", "cat", custom_path])
                            if not read_ok:
                                existing = "#!/bin/sh\nexec tail -n +3 $0\n"
                            marker_start = "# NEXIS-RECOVERY-BEGIN"
                            marker_end = "# NEXIS-RECOVERY-END"
                            # Load the filesystem drivers the kernel/initramfs actually
                            # live on (a missing one means "file not found" at boot).
                            grub_fs_modules = []
                            for fstype in (k.get("kernel_fstype"), k.get("init_fstype")):
                                module = {"btrfs": "btrfs", "ext2": "ext2", "ext3": "ext2",
                                          "ext4": "ext2", "xfs": "xfs", "vfat": "fat",
                                          "f2fs": "f2fs"}.get(fstype or "")
                                if module and module not in grub_fs_modules:
                                    grub_fs_modules.append(module)
                            if not grub_fs_modules:
                                grub_fs_modules = ["ext2", "btrfs"]     # filesystem unknown
                            insmod_lines = "".join(f"  insmod {m}\n" for m in grub_fs_modules)
                            # On a btrfs subvolume root (CachyOS default) GRUB sees the
                            # top level of the filesystem, so paths need the subvolume,
                            # e.g. /@/boot/vmlinuz-linux-cachyos.
                            kernel_path = f"{k.get('kernel_fsprefix', '')}/{k['kernel_rel']}"
                            initrd_path = f"{k.get('init_fsprefix', '')}/{k['init_rel']}"
                            block = (
                                f"{marker_start}\n"
                                "menuentry 'Nexis Recovery' {\n"
                                "  insmod part_gpt\n"
                                f"{insmod_lines}"
                                f"  search --no-floppy --fs-uuid --set=root {k['kernel_uuid']}\n"
                                f"  linux {kernel_path} {cmdline}\n"
                                f"  search --no-floppy --fs-uuid --set=root {k['init_uuid']}\n"
                                f"  initrd {initrd_path}\n"
                                "}\n"
                                f"{marker_end}\n"
                            )
                            cleaned = re.sub(
                                rf"(?ms)^{re.escape(marker_start)}\n.*?^{re.escape(marker_end)}\n?",
                                "", existing)
                            write_ok, _, err = write_privileged(
                                custom_path, cleaned.rstrip() + "\n" + block, "0755")
                            if write_ok:
                                grub_config_path = next((p for p in
                                    ("/boot/grub/grub.cfg", "/boot/grub2/grub.cfg")
                                    if run(["sudo", "test", "-f", p])[0]),
                                    "/boot/grub/grub.cfg")
                                backup_ok, err = preserve_file(grub_config_path)
                                if backup_ok:
                                    ok, _, err = run([
                                        "sudo", "grub-mkconfig", "-o", grub_config_path], timeout=120)
                                else:
                                    ok = False
                                boot_entry_path = custom_path
                            else:
                                ok = False

                    if ok and boot_entry_path:
                        registered = run(["sudo", "test", "-f", boot_entry_path])[0]
                        verification_status["BOOT_ENTRY_REGISTERED"] = (
                            "VERIFIED" if registered else "FAILED")
                        discoverable = False
                        if registered and loader == "limine":
                            discoverable = run(["sudo", "grep", "-F", "# NEXIS-RECOVERY-BEGIN",
                                                boot_entry_path])[0]
                        elif registered and loader == "grub" and grub_config_path:
                            discoverable = run(["sudo", "grep", "-F", "Nexis Recovery",
                                                grub_config_path])[0]
                        elif registered and loader == "systemd-boot" and efi_mount:
                            listed, entries, _ = run([
                                "bootctl", f"--esp-path={efi_mount}", "list"], timeout=15)
                            discoverable = listed and "Nexis Recovery" in entries
                        verification_status["BOOT_ENTRY_DISCOVERABLE"] = (
                            "VERIFIED" if discoverable else "FAILED")
                        if not registered:
                            ok, err = False, "bootloader entry file was not present after registration"
                        elif not discoverable:
                            ok, err = False, (
                                "Recovery entry was written but could not be found in the "
                                "bootloader configuration/listing")
                    else:
                        verification_status["BOOT_ENTRY_REGISTERED"] = "FAILED"
                        verification_status["BOOT_ENTRY_DISCOVERABLE"] = "FAILED"
                    if not ok:
                        status(f"Could not add recovery menu entry: {err or 'unsupported layout'}")

                # ── 7. Write systemd service file ─────────────────────────
                # Type=oneshot — runs once, non-blocking
                # If service fails → boot continues normally (WantedBy, not RequiredBy)
                # Before=display-manager → catches black screen before login
                elif step_id == "install_systemd_svc":
                    system_nexis = "/usr/lib/nexis"
                    src_core = os.path.join(nexis_dir, "nexis-core")
                    if not os.path.isfile(os.path.join(src_core, "nexis", "cli.py")):
                        status("Staged recovery core is missing")
                        ok = False
                        err = "staged recovery core is missing"
                        errors.append(f"{step_id}: {err}")
                        step_state(step_id, "err")
                        progress(i + 1)
                        continue
                    active_core = system_nexis + "/nexis-core"
                    staged_core = active_core + f".new-{stage_tag}"
                    backup_core = active_core + f".old-{stage_tag}"
                    copy_commands = (
                        ["sudo", "mkdir", "-p", system_nexis],
                        ["sudo", "rm", "-rf", staged_core, backup_core],
                        ["sudo", "cp", "-a", src_core, staged_core],
                        ["sudo", "chown", "-R", "root:root", staged_core],
                        ["sudo", "chmod", "-R", "a+rX,go-w", staged_core],
                    )
                    for copy_index, copy_cmd in enumerate(copy_commands):
                        step_ok, _, err = run(copy_cmd)
                        if not step_ok:
                            ok = False
                            break
                        if copy_index == 0 and not system_nexis_dir_preexisting:
                            system_nexis_dir_created = True
                    else:
                        ok = True
                        old_exists = run(["sudo", "test", "-e", active_core])[0]
                        old_is_link = run(["sudo", "test", "-L", active_core])[0]
                        old_exists = old_exists or old_is_link
                        if old_exists != system_core_preexisting:
                            ok = False
                            err = "system Core changed since Recovery installation began"
                        elif old_is_link or (old_exists and
                                             not run(["sudo", "test", "-d", active_core])[0]):
                            ok = False
                            err = "existing system Core is not a real directory"
                        if ok and old_exists:
                            ok, _, err = run(["sudo", "mv", active_core, backup_core])
                            if ok:
                                system_core_touched = True
                                directory_backups.append((active_core, backup_core))
                        if ok:
                            ok, _, err = run(["sudo", "mv", staged_core, active_core])
                            if ok:
                                system_core_touched = True
                                if not old_exists:
                                    directory_backups.append((active_core, ""))
                            elif old_exists:
                                restored, _, restore_err = run(
                                    ["sudo", "mv", backup_core, active_core])
                                verified = (restored
                                            and run(["sudo", "test", "-d", active_core])[0]
                                            and not run(["sudo", "test", "-L", active_core])[0]
                                            and not run(["sudo", "test", "-e", backup_core])[0]
                                            and not run(["sudo", "test", "-L", backup_core])[0])
                                if verified:
                                    directory_backups.remove((active_core, backup_core))
                                    system_core_touched = False
                                else:
                                    err = (restore_err or
                                           "failed to restore and verify the previous system Core")
                        if not ok:
                            run(["sudo", "rm", "-rf", staged_core])
                        ok = ok and os.path.isfile(
                            system_nexis + "/nexis-core/nexis/cli.py")
                    if not ok:
                        status(f"Could not install root-owned recovery core: {err}")
                        errors.append(f"{step_id}: {err or 'copy failed'}")
                        step_state(step_id, "err")
                        progress(i + 1)
                        continue
                    system_core = system_nexis + "/nexis-core"
                    log_dir = "/var/log/nexis-recovery"
                    state_dir = "/var/lib/nexis-recovery"
                    log_dir_existed = run(["sudo", "test", "-d", log_dir])[0]
                    state_dir_existed = run(["sudo", "test", "-d", state_dir])[0]
                    dir_ok, _, err = run([
                        "sudo", "install", "-d", "-o", "nobody", "-g", "nobody",
                        log_dir, state_dir])
                    # install -d sets ownership only when it creates a
                    # directory. On reinstall, these paths may already exist
                    # as root-owned directories from an older install, while
                    # the health-check and snapshot services run as nobody.
                    # Normalize ownership explicitly so manual and automatic
                    # snapshots remain writable after upgrades.
                    if dir_ok:
                        dir_ok, _, err = run([
                            "sudo", "chown", "nobody:nobody", log_dir, state_dir])
                    if not log_dir_existed and run(["sudo", "test", "-d", log_dir])[0]:
                        recovery_log_dir_created = True
                    if not state_dir_existed and run(["sudo", "test", "-d", state_dir])[0]:
                        recovery_state_dir_created = True
                    if not dir_ok:
                        status(f"Could not prepare health-check directories: {err}")
                        ok = False
                        errors.append(f"{step_id}: {err or 'directory setup failed'}")
                        step_state(step_id, "err")
                        progress(i + 1)
                        continue
                    snapshot_dir = state_dir + "/snapshots"
                    snapshot_dir_existed = run(["sudo", "test", "-d", snapshot_dir])[0]
                    snap_ok, _, err = run([
                        "sudo", "install", "-d", "-o", "nobody", "-g", "nobody",
                        "-m", "0755", snapshot_dir])
                    if snap_ok:
                        snap_ok, _, err = run([
                            "sudo", "chown", "nobody:nobody", snapshot_dir])
                    if (not snapshot_dir_existed
                            and run(["sudo", "test", "-d", snapshot_dir])[0]):
                        recovery_snapshot_dir_created = True
                    if not snap_ok:
                        status(f"Could not prepare shared snapshot directory: {err}")
                        errors.append(f"{step_id}: {err or 'snapshot directory setup failed'}")
                        step_state(step_id, "err")
                        progress(i + 1)
                        continue

                    # ── 1. nexis-recovery.service ─────────────────────────
                    # This is deliberately non-boot-critical.  A health
                    # check must never delay the graphical login, even if
                    # storage is in uninterruptible I/O.  It runs after the
                    # boot target and retains a short timeout as a second
                    # layer of protection.
                    svc_check = (
                        "[Unit]\n"
                        "Description=Nexis recovery health check\n"
                        "After=multi-user.target\n"
                        "OnFailure=nexis-recovery-boot-failure.service\n"
                        "ConditionPathExists=/usr/lib/nexis/nexis-core/nexis/cli.py\n"
                        "\n"
                        "[Service]\n"
                        "Type=oneshot\n"
                        "RemainAfterExit=no\n"
                        "User=nobody\n"
                        "Group=nobody\n"
                        f"Environment=HOME={state_dir}\n"
                        f"Environment=NEXIS_LOG_DIR={log_dir}\n"
                        f"Environment=NEXIS_SNAPSHOT_DIR={snapshot_dir}\n"
                        f"Environment=PYTHONPATH={system_core}\n"
                        "Environment=NEXIS_QUIET=1\n"
                        f"ExecStart=/bin/sh -c '{recovery_python} -m nexis.cli boot-check; code=$?; "
                        "if [ \"$code\" -eq 1 ]; then exit 1; fi; exit 0'\n"
                        "TimeoutStartSec=30\n"
                        "StandardOutput=journal\n"
                        "StandardError=journal\n"
                        "\n"
                        "[Install]\n"
                        "WantedBy=multi-user.target\n"
                    )

                    # This unit is only started by OnFailure when the boot
                    # health check returns a critical finding. It is not
                    # enabled, so healthy ordinary boots never open a menu.
                    svc_boot_failure = (
                        "[Unit]\n"
                        "Description=Nexis Recovery after a critical boot health finding\n"
                        "After=multi-user.target nexis-recovery.service\n"
                        "OnFailure=graphical.target\n"
                        "Conflicts=getty@tty1.service display-manager.service\n"
                        "\n"
                        "[Service]\n"
                        "Type=idle\n"
                        "StandardInput=tty\n"
                        "StandardOutput=tty\n"
                        "StandardError=tty\n"
                        "TTYPath=/dev/tty1\n"
                        "TTYReset=yes\n"
                        "TTYVHangup=yes\n"
                        f"Environment=HOME={state_dir}\n"
                        f"Environment=NEXIS_LOG_DIR={log_dir}\n"
                        f"Environment=NEXIS_SNAPSHOT_DIR={snapshot_dir}\n"
                        f"Environment=PYTHONPATH={system_core}\n"
                        "Environment=NEXIS_RECOVERY_MODE=1\n"
                        "ExecStartPre=/usr/bin/clear\n"
                        f"ExecStart={recovery_python} -m nexis.cli repair\n"
                        "ExecStopPost=/usr/bin/systemd-run --quiet --on-active=2s /usr/bin/systemctl start graphical.target\n"
                        "Restart=no\n"
                    )

                    # The native bootloader entry starts the installed kernel.
                    # Takes over the TTY and runs nexis repair interactively.
                    # ConditionKernelCommandLine ensures it only activates
                    # when the user explicitly chose Nexis Recovery at boot.
                    svc_tty = (
                        "[Unit]\n"
                        "Description=Nexis Recovery — interactive repair terminal\n"
                        "After=local-fs.target sysinit.target\n"
                        "ConditionKernelCommandLine=nexis_recovery\n"
                        "OnFailure=graphical.target\n"
                        "Conflicts=getty@tty1.service display-manager.service\n"
                        "\n"
                        "[Service]\n"
                        "Type=idle\n"
                        "StandardInput=tty\n"
                        "StandardOutput=tty\n"
                        "StandardError=tty\n"
                        "TTYPath=/dev/tty1\n"
                        "TTYReset=yes\n"
                        "TTYVHangup=yes\n"
                        f"Environment=HOME={state_dir}\n"
                        f"Environment=NEXIS_LOG_DIR={log_dir}\n"
                        f"Environment=NEXIS_SNAPSHOT_DIR={snapshot_dir}\n"
                        f"Environment=PYTHONPATH={system_core}\n"
                        "Environment=NEXIS_RECOVERY_MODE=1\n"
                        "ExecStartPre=/usr/bin/clear\n"
                        f"ExecStart={recovery_python} -m nexis.cli repair\n"
                        "ExecStopPost=/usr/bin/systemd-run --quiet --on-active=2s /usr/bin/systemctl start graphical.target\n"
                        "Restart=no\n"
                        "\n"
                        "[Install]\n"
                        "WantedBy=multi-user.target\n"
                    )

                    svc_plasma_watch = (
                        "[Unit]\n"
                        "Description=Watch active KDE Plasma sessions for a shell crash\n"
                        "After=multi-user.target systemd-logind.service\n"
                        "ConditionPathExists=/usr/lib/nexis/nexis-core/nexis/plasma_watch.py\n"
                        "\n"
                        "[Service]\n"
                        "Type=simple\n"
                        f"Environment=PYTHONPATH={system_core}\n"
                        f"ExecStart={recovery_python} -m nexis.plasma_watch\n"
                        "Restart=on-failure\n"
                        "RestartSec=5\n"
                        "TimeoutStartSec=15\n"
                        "StandardOutput=journal\n"
                        "StandardError=journal\n"
                        "\n"
                        "[Install]\n"
                        "WantedBy=multi-user.target\n"
                    )
                    svc_plasma_recovery = (
                        "[Unit]\n"
                        "Description=Nexis KDE Plasma crash recovery terminal\n"
                        "After=local-fs.target systemd-logind.service\n"
                        "Conflicts=getty@tty1.service display-manager.service\n"
                        "\n"
                        "[Service]\n"
                        "Type=idle\n"
                        "StandardInput=tty\n"
                        "StandardOutput=tty\n"
                        "StandardError=tty\n"
                        "TTYPath=/dev/tty1\n"
                        "TTYReset=yes\n"
                        "TTYVHangup=yes\n"
                        f"Environment=HOME={state_dir}\n"
                        f"Environment=NEXIS_LOG_DIR={log_dir}\n"
                        f"Environment=NEXIS_SNAPSHOT_DIR={snapshot_dir}\n"
                        f"Environment=PYTHONPATH={system_core}\n"
                        "Environment=NEXIS_RECOVERY_MODE=1\n"
                        "ExecStartPre=/usr/bin/clear\n"
                        f"ExecStart={recovery_python} -m nexis.cli plasma-recovery /run/nexis/plasma-crash.json\n"
                        "ExecStopPost=/usr/bin/systemd-run --quiet --on-active=2s /usr/bin/systemctl start graphical.target\n"
                        "Restart=no\n"
                    )

                    # Write both service files
                    def write_svc(name, body):
                        path = f"/usr/lib/systemd/system/{name}"
                        return write_privileged(path, body)

                    service_results = [
                        write_svc("nexis-recovery.service", svc_check),
                        write_svc("nexis-recovery-tty.service", svc_tty),
                        write_svc("nexis-recovery-boot-failure.service", svc_boot_failure),
                        write_svc("nexis-plasma-watch.service", svc_plasma_watch),
                        write_svc("nexis-plasma-recovery.service", svc_plasma_recovery),
                    ]
                    ok = all(result[0] for result in service_results)
                    err = next((result[2] for result in service_results if not result[0]), "")

                # ── 8. Enable systemd services ────────────────────────────
                elif step_id == "enable_systemd_svc":
                    reload_ok, _, err = run(["sudo", "systemctl", "daemon-reload"])
                    ok1, _, err1 = run(
                        ["sudo", "systemctl", "enable", "nexis-recovery.service"])
                    ok2, _, err2 = run(
                        ["sudo", "systemctl", "enable", "nexis-recovery-tty.service"])
                    # Do not start recovery automation while the installer is
                    # still changing core files, services, and boot entries.
                    # It will become active on the next boot.
                    ok3, _, err3 = run(
                        ["sudo", "systemctl", "enable", "nexis-plasma-watch.service"])
                    ok = reload_ok and ok1 and ok2 and ok3
                    err = err or err1 or err2 or err3

                elif step_id == "write_manifest":
                    manifest = {
                        "version": NEXIS_RECOVERY_PAYLOAD_VERSION,
                        "loader": loader,
                        "boot_entry_path": boot_entry_path,
                        "grub_config_path": grub_config_path,
                        "efi_mount": efi_mount,
                        "efi_core_path": os.path.join(efi_dir, "nexis-core"),
                        "system_core": system_core,
                        "python": recovery_python,
                    }
                    ok, _, err = write_privileged(
                        "/usr/lib/nexis/recovery-install.json",
                        json.dumps(manifest, indent=2) + "\n")

            except Exception as exc:
                ok = False
                err = str(exc)
                status(f"{step_id.replace('_', ' ').title()} failed: {exc}")

            if ok:
                record_completed_step(step_id)
            step_state(step_id, "done" if ok else "err")
            if not ok:
                errors.append(f"{step_id}: {err or 'operation failed'}")
            progress(i + 1)

        # Do not declare success until all independently-written components
        # agree on one complete installation.
        if not errors:
            consistency_checks = [
                (["sudo", "test", "-f", "/usr/lib/nexis/nexis-core/nexis/cli.py"],
                 "system recovery core is missing"),
                (["sudo", "test", "-d", os.path.join(efi_dir or "", "nexis-core")],
                 "EFI recovery core is missing"),
                (["sudo", "test", "-f", "/usr/lib/nexis/recovery-install.json"],
                 "recovery manifest is missing"),
                (["sudo", "systemctl", "is-enabled", "nexis-recovery.service"],
                 "recovery service is not enabled"),
            ]
            for check, description in consistency_checks:
                check_ok, _, check_err = run(check, timeout=15)
                if not check_ok:
                    errors.append(f"final consistency check: {description}: {check_err}")
            fs_ok, fs_error = validate_efi_target(efi_mount)
            if fs_ok:
                fs_ok, _, fs_error = verify_tree_copy(
                    system_core, os.path.join(efi_dir or "", "nexis-core"))
            verification_status["FILESYSTEM_VALIDATED"] = (
                "VERIFIED" if fs_ok else "FAILED")
            if not fs_ok:
                errors.append("final filesystem validation failed: " +
                              (fs_error or "Recovery files did not verify"))
            if not self._check_nexis_core_installed():
                errors.append("final manifest validation failed")

        # Roll back every changed path if any step fails. Existing files and
        # directories are restored first; paths created by this attempt are
        # removed. Then clean up newly installed services and menu entries.
        if errors and not stale:
            rollback_attempted = True
            for operation in operations:
                operation["state"] = "ROLLBACK_STARTED"
                operation["timestamp"] = time.time()
            journal_ok, _, journal_err = sync_journal("ROLLBACK_STARTED")
            if not journal_ok:
                rollback_failures.append(f"could not record rollback start: {journal_err}")
            # The local staging copy is transactional too.  Restore the old
            # copy if one existed; quarantine the changed copy for inspection.
            quarantine_local_core()
            restore_local_core_backup()
            for active_path, backup_path in reversed(file_backups):
                operation = next((op for op in operations
                                  if op.get("destination_path") == active_path), {})
                rollback_owned_file(active_path, backup_path,
                                    operation.get("previous_sha256", ""))
            for active_path in reversed(new_files):
                operation = next((op for op in operations
                                  if op.get("destination_path") == active_path), {})
                rollback_owned_file(active_path, expected_hash=operation.get("new_sha256", ""))
            for active_path, backup_path in reversed(directory_backups):
                rollback_owned_directory(active_path, backup_path)
            if (system_core_touched and not any(
                    path == system_core for path, _backup in directory_backups)):
                rollback_owned_directory("/usr/lib/nexis/nexis-core", "")
            if efi_dir and not efi_core_preexisting:
                rollback_owned_directory(os.path.join(efi_dir, "nexis-core"), "")
            if recovery_state_dir_created:
                run(["sudo", "rm", "-rf", "/var/lib/nexis-recovery"])
            elif recovery_snapshot_dir_created:
                run(["sudo", "rm", "-rf", "/var/lib/nexis-recovery/snapshots"])
            if recovery_log_dir_created:
                run(["sudo", "rm", "-rf", "/var/log/nexis-recovery"])
            if venv_created:
                run(["sudo", "rm", "-rf", "/usr/lib/nexis/venv"])
            if nexis_dir_created:
                try:
                    os.rmdir(nexis_dir)
                except OSError:
                    pass
        if errors and not preexisting_install:
            # Bootloader files are restored only through the transaction's
            # verified file-operation records above. Avoid editing or deleting
            # paths here based only on the selected loader or a stale manifest.
            rollback_run(["sudo", "systemctl", "disable", "--now",
                          "nexis-plasma-watch.service", "nexis-recovery.service",
                          "nexis-recovery-tty.service"])
            if efi_dir and os.path.normpath(efi_dir).endswith("/EFI/nexis"):
                if efi_dir_created:
                    run(["sudo", "rmdir", efi_dir])
            rollback_run(["sudo", "systemctl", "daemon-reload"])
        if errors and system_nexis_dir_created:
            # Only remove the directory we created, and only when it is now
            # empty.  Never recursively delete /usr/lib/nexis on rollback.
            run(["sudo", "rmdir", "/usr/lib/nexis"])
        if not errors:
            for active_path, backup_path in file_backups:
                cleanup_verified_file_backup(active_path, backup_path)
            # Retain directory and local Core backups: this transaction does
            # not yet have a per-file tree manifest to verify before deletion.

        rollback_complete = rollback_attempted and not rollback_failures
        if rollback_failures:
            errors.extend(rollback_failures)
        if errors:
            for operation in operations:
                operation["state"] = "ROLLBACK_FAILED" if rollback_failures else "ROLLBACK_COMPLETED"
                operation["error"] = "; ".join(rollback_failures) if rollback_failures else ""
                operation["timestamp"] = time.time()
            sync_journal("rollback-incomplete" if rollback_failures else "rolled-back")
            if not rollback_failures and not stale:
                run(["sudo", "rm", "-f", journal_path])
        else:
            for operation in operations:
                operation["state"] = "COMMITTED"
                operation["timestamp"] = time.time()
            journal_ok, _, journal_err = sync_journal("committed")
            if not journal_ok:
                errors.append(f"could not finalize install journal: {journal_err or 'write failed'}")
            else:
                run(["sudo", "rm", "-f", journal_path])

        # ── Finish ────────────────────────────────────────────────────────
        def finish():
            self._running = False
            self._recovery_installed = self._check_nexis_core_installed()
            if not self._recovery_installed and not errors:
                errors.append("installation manifest could not be verified")
            verification_status["INSTALLATION_SUCCESSFUL"] = (
                "VERIFIED" if not errors and self._recovery_installed else "FAILED")
            self._operation_manager.finish(operation_id, not errors)
            if self._active_operation_id == operation_id:
                self._active_operation_id = None
            if errors:
                if rollback_failures:
                    for key in ("FILESYSTEM_VALIDATED", "BOOT_ENTRY_REGISTERED",
                                "BOOT_ENTRY_DISCOVERABLE"):
                        verification_status[key] = "UNKNOWN_ROLLBACK_FAILED"
                elif rollback_complete:
                    for key in ("FILESYSTEM_VALIDATED", "BOOT_ENTRY_REGISTERED",
                                "BOOT_ENTRY_DISCOVERABLE"):
                        if verification_status[key] == "VERIFIED":
                            verification_status[key] = "ROLLED_BACK"
            verification_text = "\n".join(
                f"{key}: {value}" for key, value in verification_status.items())
            self._log_command_history(
                "Install Nexis Recovery System", not errors)
            if not errors:
                msg = (
                    f"✓ Recovery files and the {loader} menu entry passed installation checks.\n"
                    "Recovery boot has not been tested. Select the entry during a planned "
                    "test boot to verify the Recovery environment.")
                self._recovery_install_summary_lbl.set_label(
                    f"✓ Installation complete. {len(install_records)} file or service locations "
                    "were installed, updated, or verified above.\n\nVerification status:\n"
                    + verification_text)
                self._recovery_install_summary_lbl.remove_css_class("recovery-err")
                self._recovery_install_summary_lbl.add_css_class("recovery-ok")
            else:
                msg = "Recovery installation stopped: " + "; ".join(errors)
                self._recovery_install_summary_lbl.set_label(
                    "⚠ Installation did not complete. The locations above were attempted; "
                    "review the error below before trying again.\n\nVerification status:\n"
                    + verification_text)
                self._recovery_install_summary_lbl.remove_css_class("recovery-ok")
                self._recovery_install_summary_lbl.add_css_class("recovery-err")
            self._recovery_status_lbl.set_label(msg)
            for css in ("recovery-ok", "recovery-warn", "recovery-err"):
                self._recovery_status_lbl.remove_css_class(css)
            self._recovery_status_lbl.add_css_class(
                "recovery-ok" if not errors else "recovery-err")
            self._recovery_close_btn.set_label("Close")
            if not errors:
                self._recovery_close_btn.set_label("Close — view Uninstall")
            self._recovery_close_btn.set_sensitive(True)
            if not errors:
                self._recovery_progress.set_fraction(1.0)
                self._recovery_progress.set_text("100%")
                self._recovery_progress_label.set_label(
                    "Download / installation progress: 100% — complete")
            else:
                self._recovery_progress.set_text("Stopped")
                self._recovery_progress_label.set_label(
                    "Download / installation progress: stopped — see error details")
            self._refresh_recovery_status()
            if not errors and self._recovery_installed:
                self._recovery_take_snapshot(automatic=True)

        if lock_file is not None:
            import fcntl
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            lock_file.close()
        GLib.idle_add(finish)

    # ── Recovery actions ──────────────────────────────────────────────────────

    # ── Recovery actions ──────────────────────────────────────────────────────

    def _show_recovery_uninstall_password_dialog(self, on_authorized):
        """Authenticate Recovery Uninstall locally without changing the sudo bar."""
        popup = Adw.Window(transient_for=self, modal=True,
                           title="Authorize Recovery Uninstall")
        popup.set_default_size(460, -1)
        popup.set_resizable(False)
        popup.set_decorated(False)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.add_css_class("sound-wizard-card")
        box.set_margin_top(22); box.set_margin_bottom(22)
        box.set_margin_start(22); box.set_margin_end(22)
        self._prepare_popup_window(popup, None, box)
        title = Gtk.Label(label="Authorize Recovery Uninstall")
        title.add_css_class("sound-wizard-title")
        message = Gtk.Label(
            label="Enter your sudo password to remove Nexis Recovery. "
                  "This does not change the shared authentication bar.")
        message.add_css_class("recovery-sub")
        message.set_wrap(True); message.set_xalign(0)
        entry = Gtk.Entry()
        entry.set_visibility(False)
        entry.set_placeholder_text("sudo password")
        entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        entry.set_input_hints(Gtk.InputHints.NO_SPELLCHECK | Gtk.InputHints.PRIVATE)
        error = Gtk.Label(label="")
        error.add_css_class("recovery-err")
        error.set_wrap(True); error.set_xalign(0); error.set_visible(False)
        spinner = Gtk.Spinner()
        spinner.set_visible(False)
        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cancel = Gtk.Button(label="Cancel")
        authorize = Gtk.Button(label="Authorize and uninstall")
        authorize.add_css_class("destructive-action")
        buttons.append(cancel); buttons.append(authorize)
        box.append(title); box.append(message); box.append(entry)
        box.append(error); box.append(spinner); box.append(buttons)
        popup.set_content(box)

        def submit(*_args):
            password = entry.get_text()
            if not password:
                error.set_label("Enter your sudo password.")
                error.set_visible(True)
                return
            entry.set_sensitive(False); authorize.set_sensitive(False)
            cancel.set_sensitive(False); spinner.set_visible(True); spinner.start()
            error.set_visible(False)

            def worker():
                ok, detail = self._verify_sudo_password(password)

                def finish_auth():
                    spinner.stop(); spinner.set_visible(False)
                    if ok:
                        popup.close()
                        on_authorized(password)
                    else:
                        entry.set_sensitive(True); authorize.set_sensitive(True)
                        cancel.set_sensitive(True)
                        error.set_label("Authentication failed" +
                                        (f": {' '.join(detail.split())[:180]}"
                                         if detail else "."))
                        error.set_visible(True); entry.grab_focus()
                    return GLib.SOURCE_REMOVE

                GLib.idle_add(finish_auth)

            threading.Thread(target=worker, daemon=True).start()

        authorize.connect("clicked", submit)
        entry.connect("activate", submit)
        cancel.connect("clicked", lambda *_: popup.close())
        popup.present()
        GLib.idle_add(lambda: (entry.grab_focus(), False)[1])

    def _recovery_uninstall(self, confirmed=False, confirmed_manifest=None,
                            sudo_validated=False, sudo_password=None):
        """Remove the installed Recovery files and native menu entry."""
        manifest_path = "/usr/lib/nexis/recovery-install.json"
        # Recovery uninstall is fully independent of the sudo auth bar and of
        # the askpass popup: it uses only the password typed in its own dialog.
        manifest_env = os.environ.copy()
        manifest_env.pop("SUDO_ASKPASS", None)
        manifest_env.pop("NEXIS_SUDO_ASKPASS_SOCKET", None)
        try:
            import json, re, shlex
            with open(manifest_path, encoding="utf-8") as manifest_file:
                manifest = json.load(manifest_file)
        except Exception:
            manifest = {}
        manifest = self._validate_recovery_manifest(manifest)
        if manifest is None:
            if self._recovery_leftover_paths():
                self._recovery_cleanup_leftovers()
            else:
                self._term_write("No Nexis Recovery files were found.\n", "ok")
                self._refresh_recovery_status()
            return
        if confirmed_manifest is not None and manifest != confirmed_manifest:
            self._term_write(
                "Recovery manifest changed after the confirmation prompt. "
                "No files were removed; review the installation state and try again.\n", "err")
            return
        if not confirmed:
            targets = [
                manifest["boot_entry_path"], manifest["efi_core_path"],
                "/usr/lib/systemd/system/nexis-recovery.service",
                "/usr/lib/systemd/system/nexis-recovery-tty.service",
                "/usr/lib/systemd/system/nexis-recovery-boot-failure.service",
                "/usr/lib/systemd/system/nexis-plasma-watch.service",
                "/usr/lib/systemd/system/nexis-plasma-recovery.service",
            ]
            if manifest.get("grub_config_path"):
                targets.append(manifest["grub_config_path"])
            targets.extend(self._RECOVERY_DIRS)
            targets.append(manifest_path)
            self._confirm_managed_action(
                "recovery_uninstall", targets,
                lambda: self._recovery_uninstall(
                    confirmed=True, confirmed_manifest=manifest))
            return
        if not sudo_validated:
            self._show_recovery_uninstall_password_dialog(
                lambda pw: self._recovery_uninstall(
                    confirmed=True, confirmed_manifest=manifest,
                    sudo_validated=True, sudo_password=pw))
            return
        self._term_write("\n--- Uninstalling Nexis Recovery ---\n", "info")
        loader = manifest.get("loader")
        entry = manifest.get("boot_entry_path")

        # The dialog's password lives only in this holder, only until the
        # uninstall finishes or aborts. Each privileged call gets it on sudo's
        # stdin (-S, ignoring any cached ticket with -k), so no askpass popup,
        # no shared sudo ticket and no sudo-bar state is involved.
        pw_holder = [sudo_password]

        def sudo_run(argv, timeout):
            return subprocess.run(
                ["sudo", "-S", "-k", "-p", ""] + list(argv),
                input=(pw_holder[0] or "") + "\n", capture_output=True,
                text=True, timeout=timeout, env=manifest_env)

        # The sudo checks below block while sudo runs, so they must not run on
        # the GTK main thread (that froze the window). Run them in a worker
        # thread and continue on the main thread when they finish.
        def validate():
            err = None
            try:
                ownership = sudo_run(["stat", "-c", "%u:%a", manifest_path], 30)
                owner, mode = ownership.stdout.strip().split(":", 1)
                target_is_link = sudo_run(["test", "-L", entry], 20).returncode == 0
                if ownership.returncode != 0:
                    raise ValueError("sudo could not stat the manifest (sudo failed or was cancelled)")
                if owner != "0":
                    raise ValueError(f"manifest is owned by uid {owner}, not root")
                if int(mode, 8) & 0o022:
                    raise ValueError(f"manifest mode {mode} is group/world-writable")
                if target_is_link:
                    raise ValueError(f"boot entry {entry} is a symlink")
            except subprocess.TimeoutExpired:
                err = ("Cannot uninstall Recovery: a sudo check timed out. "
                       "No files were removed; try again.\n")
            except (OSError, ValueError) as exc:
                err = ("Cannot safely uninstall Recovery: the manifest or boot-entry target "
                       f"failed its ownership/symlink check ({exc}). No files were removed.\n")
            if err is None:
                # Revalidate the ESP at uninstall time. A previously valid manifest
                # does not prove that the mount or any directory in its destination
                # chain is still the same safe filesystem.
                efi_mount = manifest["efi_mount"]
                efi_core = manifest["efi_core_path"]
                try:
                    if not os.path.ismount(efi_mount):
                        raise ValueError("EFI path is no longer an active mountpoint")
                    mount_check = sudo_run(
                        ["findmnt", "-n", "-o", "TARGET,FSTYPE,OPTIONS",
                         "--target", efi_mount], 20)
                    fields = mount_check.stdout.split()
                    if mount_check.returncode != 0 or len(fields) < 3:
                        raise ValueError("could not identify the EFI filesystem")
                    mount_target, fstype, options = fields[0], fields[1].lower(), fields[2].split(",")
                    if os.path.realpath(mount_target) != os.path.realpath(efi_mount):
                        raise ValueError("EFI path resolves to a different mount")
                    if fstype not in {"vfat", "fat", "msdos"} or "rw" not in options:
                        raise ValueError("EFI filesystem is not a writable FAT mount")
                    path_check = (
                        "import os,stat,sys\n"
                        "mount,target=sys.argv[1:]\n"
                        "expected=os.path.join(mount,'EFI','nexis','nexis-core')\n"
                        "if target!=expected: raise SystemExit('EFI target differs from manifest layout')\n"
                        "if not os.path.ismount(mount): raise SystemExit('EFI mountpoint changed')\n"
                        "root=os.path.realpath(mount)\n"
                        "if os.path.commonpath((os.path.realpath(target),root))!=root: raise SystemExit('EFI target escaped mountpoint')\n"
                        "cur=mount\n"
                        "for part in ('EFI','nexis','nexis-core'):\n"
                        " cur=os.path.join(cur,part)\n"
                        " try: st=os.lstat(cur)\n"
                        " except FileNotFoundError: break\n"
                        " if not stat.S_ISDIR(st.st_mode): raise SystemExit('unexpected EFI path type: '+cur)\n"
                    )
                    path_check_result = sudo_run(
                        ["python3", "-c", path_check, efi_mount, efi_core], 20)
                    if path_check_result.returncode != 0:
                        raise ValueError(path_check_result.stderr.strip()
                                         or "unsafe EFI destination path")
                except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                    err = ("Cannot safely uninstall Recovery: EFI mount/path validation failed "
                           f"({exc}). No files were removed.\n")
            GLib.idle_add(done, err)

        def done(err):
            if err:
                pw_holder[0] = None
                self._term_write(err, "err")
            else:
                proceed()
            return GLib.SOURCE_REMOVE

        def proceed():
            commands = [
                ["sudo", "-A", "systemctl", "stop", "nexis-plasma-watch.service",
                 "nexis-plasma-recovery.service", "nexis-recovery.service",
                 "nexis-recovery-tty.service", "nexis-recovery-boot-failure.service"],
                ["sudo", "-A", "systemctl", "disable", "nexis-plasma-watch.service",
                 "nexis-recovery.service", "nexis-recovery-tty.service",
                 "nexis-recovery-boot-failure.service"],
                ["sudo", "-A", "rm", "-f",
                 "/usr/lib/systemd/system/nexis-recovery.service",
                 "/usr/lib/systemd/system/nexis-recovery-tty.service",
                 "/usr/lib/systemd/system/nexis-recovery-boot-failure.service",
                 "/usr/lib/systemd/system/nexis-plasma-watch.service",
                 "/usr/lib/systemd/system/nexis-plasma-recovery.service"],
            ]
            if loader == "limine":
                remove_block = (
                    "import re,sys; p=sys.argv[1]; "
                    "s=open(p,encoding='utf-8').read(); "
                    "t,n=re.subn(r'(?ms)^# NEXIS-RECOVERY-BEGIN\\n.*?^# NEXIS-RECOVERY-END\\n?', '', s); "
                    "n and open(p,'w',encoding='utf-8').write(t.rstrip()+'\\n')")
                commands.append(
                    ["sudo", "-A", "python3", "-c", remove_block, entry])
            elif loader == "grub":
                custom = "/etc/grub.d/40_custom"
                remove_block = (
                    "import re,sys; p=sys.argv[1]; "
                    "s=open(p,encoding='utf-8').read(); "
                    "t,n=re.subn(r'(?ms)^# NEXIS-RECOVERY-BEGIN\\n.*?^# NEXIS-RECOVERY-END\\n?', '', s); "
                    "n and open(p,'w',encoding='utf-8').write(t.rstrip()+'\\n')")
                commands.append(
                    ["sudo", "-A", "python3", "-c", remove_block, custom])
                grub_cfg = manifest.get("grub_config_path", "/boot/grub/grub.cfg")
                if grub_cfg in ("/boot/grub/grub.cfg", "/boot/grub2/grub.cfg"):
                    commands.append(["sudo", "-A", "grub-mkconfig", "-o", grub_cfg])
            elif loader == "systemd-boot" and entry:
                commands.append(["sudo", "-A", "rm", "-f", entry])
            efi_core = manifest.get("efi_core_path")
            # Only ever delete exactly <ESP>/EFI/nexis/nexis-core: the Recovery
            # copy on the EFI partition. Never anything under /usr (the shared
            # /usr/lib/nexis/nexis-core used by the GUI), never /EFI/nexis itself
            # (may hold files from another tool), and never across filesystems.
            expected_efi_core = os.path.join(
                manifest["efi_mount"], "EFI", "nexis", "nexis-core")
            if (efi_core == expected_efi_core
                    and not efi_core.startswith(("/usr/", "/home/", "/var/", "/etc/"))):
                commands.append(["sudo", "-A", "rm", "-rf", "--one-file-system",
                                 "--", efi_core])
            elif efi_core:
                self._term_write(
                    f"Skipped removing {efi_core}: not the expected Recovery EFI path.\n",
                    "err")
            # /usr/lib/nexis/nexis-core is shared with the main application, so
            # it is left in place. Everything else Recovery created goes: its
            # state/snapshots, logs and private venv (fixed, Recovery-named
            # directories), then the manifest last so a failed run can be retried.
            commands.append(
                ["sudo", "-A", "rm", "-rf", "--one-file-system", "--"]
                + list(self._RECOVERY_DIRS))
            commands.extend([
                ["sudo", "-A", "rm", "-f", manifest_path],
                ["sudo", "-A", "rmdir", "--ignore-fail-on-non-empty", "/usr/lib/nexis"],
                ["sudo", "-A", "systemctl", "daemon-reload"],
            ])
            # Each separate `sudo -A` started by the command runner is a new
            # session with its own sudo ticket, so ~8 commands meant ~8 password
            # popups (and any cancel/timeout aborted the uninstall). Run the whole
            # removal as ONE privileged shell instead. Same steps, same order,
            # same failure rule: the first two (stop/disable) may fail, the rest
            # are chained with && and stop at the first failure.
            def _plain(argv):
                argv = list(argv)
                if argv[:2] == ["sudo", "-A"]:
                    argv = argv[2:]
                return shlex.join(argv)
            script = (_plain(commands[0]) + "; " + _plain(commands[1]) + "; "
                      + " && ".join(_plain(c) for c in commands[2:]))
            password, pw_holder[0] = pw_holder[0], None
            self._recovery_run_privileged_script(script, password)

        threading.Thread(target=validate, daemon=True).start()

    def _recovery_take_snapshot(self, automatic=False):
        if not self._require_sudo(): return
        heading = ("\n--- Creating the first Recovery snapshot ---\n" if automatic
                   else "\n--- Taking system snapshot ---\n")
        self._term_write(heading, "info")
        # Use the real system-wide core (/usr/lib/nexis/nexis-core,
        # world-readable at 755) rather than the local staging copy —
        # matches _check_nexis_core_installed, which now reports
        # "installed" based on this same path. Falls back to the local
        # copy if the system one somehow isn't there, so this still
        # works for anyone who installed before this fix.
        import json, shlex
        system_core = "/usr/lib/nexis/nexis-core"
        local_core = os.path.expanduser("~/.local/share/nexis/nexis-core")
        core_dir = system_core if os.path.isfile(os.path.join(system_core, "nexis", "cli.py")) else local_core
        if not os.path.isfile(os.path.join(core_dir, "nexis", "cli.py")):
            self._term_write("Recovery core is not installed.\n", "error")
            return
        python = "/usr/bin/python3"
        try:
            with open("/usr/lib/nexis/recovery-install.json", encoding="utf-8") as f:
                python = json.load(f).get("python", python)
        except (OSError, ValueError):
            pass
        snapshot_dir = "/var/lib/nexis-recovery/snapshots"
        argv = ["sudo", "-A", "env", "HOME=/var/lib/nexis-recovery",
                "NEXIS_LOG_DIR=/var/log/nexis-recovery",
                f"NEXIS_SNAPSHOT_DIR={snapshot_dir}", f"PYTHONPATH={core_dir}",
                python, "-m", "nexis.cli", "snapshot", "take"]

        def snapshot_after_auth(authenticated):
            if not authenticated:
                self._term_write(
                    "Sudo authentication failed or was cancelled. Enter your password in the sudo bar, then retry the snapshot.\n",
                    "err")
                self._reset_sudo_bar()
                self._show_sudo_required_overlay()
                return
            self._run_internal_command(
                argv, on_done=lambda _success: GLib.idle_add(
                    self._refresh_recovery_status))

        # Do an explicit, non-interactive validation first. If sudo's cached
        # credentials expired, -A invokes Nexis's GUI askpass dialog before
        # the snapshot command starts instead of failing without context.
        self._run_internal_command(
            ["sudo", "-A", "-v"], on_done=snapshot_after_auth)

    def _recovery_check_system(self):
        self._term_write("\n--- Nexis System Check ---\n", "info")
        import json, shlex
        system_core = "/usr/lib/nexis/nexis-core"
        local_core = os.path.expanduser("~/.local/share/nexis/nexis-core")
        core_dir = system_core if os.path.isfile(os.path.join(system_core, "nexis", "cli.py")) else local_core
        if not os.path.isfile(os.path.join(core_dir, "nexis", "cli.py")):
            self._term_write("Recovery core is not installed.\n", "error")
            return
        python = "/usr/bin/python3"
        try:
            with open("/usr/lib/nexis/recovery-install.json", encoding="utf-8") as f:
                python = json.load(f).get("python", python)
        except (OSError, ValueError):
            pass
        argv = ["sudo", "-A", "env", "HOME=/var/lib/nexis-recovery",
                "NEXIS_LOG_DIR=/var/log/nexis-recovery",
                "NEXIS_SNAPSHOT_DIR=/var/lib/nexis-recovery/snapshots",
                f"PYTHONPATH={core_dir}", python, "-m", "nexis.cli", "check"]
        self._run_internal_command(argv, cwd=core_dir)

    # =========================================================================
    # v9.0 — Diagnostics Report page
    # =========================================================================
    def _build_diagnostics_page(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.set_vexpand(True)

        # Toolbar
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        toolbar.set_margin_top(18); toolbar.set_margin_bottom(10)
        toolbar.set_margin_start(22); toolbar.set_margin_end(22)

        title = Gtk.Label(label="System Diagnostics")
        title.add_css_class("section-title"); title.set_hexpand(True)
        title.set_halign(Gtk.Align.START)

        run_btn = Gtk.Button(label="▶  Run Scan")
        run_btn.add_css_class("diag-run-btn")
        run_btn.connect("clicked", lambda _: self._run_diagnostics())
        self._gate_sudo_button(run_btn)

        # Export format chooser
        fmt_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        fmt_lbl = Gtk.Label(label="Export as:"); fmt_lbl.add_css_class("sudo-label")
        self._diag_fmt = Gtk.DropDown.new_from_strings(["Markdown (.md)", "Plain Text (.txt)", "HTML (.html)"])
        self._diag_fmt.set_selected(0)
        self._diag_redact = Gtk.CheckButton(label="Redact private identifiers")
        self._diag_redact.set_tooltip_text(
            "Redact hostnames, private addresses, MAC addresses, usernames and machine IDs in the exported copy.")

        export_btn = Gtk.Button(label="💾  Save Report")
        export_btn.add_css_class("diag-export-btn")
        export_btn.connect("clicked", self._export_diagnostics)
        self._gate_sudo_button(export_btn)

        fmt_box.append(fmt_lbl); fmt_box.append(self._diag_fmt)
        fmt_box.append(self._diag_redact); fmt_box.append(export_btn)

        toolbar.append(title)
        toolbar.append(run_btn)
        toolbar.append(fmt_box)
        outer.append(toolbar)

        sep = Gtk.Separator(); sep.add_css_class("dim-sep"); outer.append(sep)

        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self._diag_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self._diag_box.set_margin_top(16); self._diag_box.set_margin_bottom(22)
        self._diag_box.set_margin_start(22); self._diag_box.set_margin_end(22)

        placeholder = Gtk.Label(label="Click  ▶ Run Scan  to collect system information.")
        placeholder.add_css_class("sudo-label")
        placeholder.set_halign(Gtk.Align.CENTER); placeholder.set_valign(Gtk.Align.CENTER)
        placeholder.set_vexpand(True)
        self._diag_placeholder = placeholder
        self._diag_box.append(placeholder)

        scroll.set_child(self._diag_box)
        outer.append(scroll)

        self._diag_data: dict = {}
        return outer

    def _run_diagnostics(self):
        self._diag_placeholder.set_visible(False)
        # Clear old cards
        child = self._diag_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            if child is not self._diag_placeholder:
                self._diag_box.remove(child)
            child = nxt

        spinner_lbl = Gtk.Label(label="Collecting system info…")
        spinner_lbl.add_css_class("sudo-label"); spinner_lbl.set_halign(Gtk.Align.CENTER)
        self._diag_box.append(spinner_lbl)
        self._start_tracked_worker(self._collect_diag_thread,
                                   args=(spinner_lbl,), name="nexis-diagnostic-collection")

    @staticmethod
    def _run_diagnostic_command(argv, timeout=10):
        if (not isinstance(argv, (list, tuple)) or not argv
                or any(not isinstance(arg, str) or "\x00" in arg for arg in argv)):
            return CommandResult(False, error_category="invalid_command")
        try:
            result = subprocess.run(list(argv), capture_output=True, text=True,
                                    timeout=timeout, check=False)
        except subprocess.TimeoutExpired as exc:
            stdout = exc.stdout or ""
            stderr = exc.stderr or ""
            if isinstance(stdout, bytes):
                stdout = stdout.decode("utf-8", "replace")
            if isinstance(stderr, bytes):
                stderr = stderr.decode("utf-8", "replace")
            return CommandResult(False, stdout.strip(), stderr.strip(),
                                 timed_out=True, error_category="timeout")
        except FileNotFoundError as exc:
            return CommandResult(False, stderr=str(exc), error_category="command_not_found")
        except PermissionError as exc:
            return CommandResult(False, stderr=str(exc), error_category="permission_denied")
        except OSError as exc:
            return CommandResult(False, stderr=str(exc), error_category="os_error")
        except Exception as exc:
            return CommandResult(False, stderr=str(exc), error_category="unexpected_error")
        stdout = result.stdout or ""
        stderr = result.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", "replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        return CommandResult(
            result.returncode == 0, stdout.strip(), stderr.strip(), result.returncode,
            error_category=None if result.returncode == 0 else "command_failed")

    def _collect_diag_thread(self, spinner_lbl):
        command_results = {}
        errors = []

        def run(argv):
            result = self._run_diagnostic_command(argv)
            command_results[shlex.join(argv)] = result.as_dict()
            if result.success:
                return result.stdout
            detail = result.error_category or "command_failed"
            if result.returncode is not None:
                detail += f" (exit {result.returncode})"
            if result.stderr:
                detail += f": {result.stderr[:300]}"
            errors.append(f"{shlex.join(argv)}: {detail}")
            return None

        unavailable = "Unavailable"
        data = {}
        os_release = run(["cat", "/etc/os-release"])
        data["OS"] = (next((line.partition("=")[2].strip().strip('"')
                            for line in os_release.splitlines()
                            if line.startswith("PRETTY_NAME=")), unavailable)
                      if os_release is not None else unavailable)
        for field, argv in (("Kernel", ["uname", "-r"]),
                            ("Architecture", ["uname", "-m"]),
                            ("Hostname", ["hostname"]),
                            ("Uptime", ["uptime", "-p"]),
                            ("CPU Cores", ["nproc"])):
            value = run(argv)
            data[field] = value if value else (unavailable if value is None else "N/A")
        cpu = run(["lscpu"])
        data["CPU"] = (next((line.partition(":")[2].strip() for line in cpu.splitlines()
                             if "model name" in line.lower()), "N/A")
                       if cpu is not None else unavailable)
        memory_text = run(["free", "-h"])
        memory = (next((line.split() for line in memory_text.splitlines()
                        if line.startswith("Mem:")), []) if memory_text is not None else None)
        data["RAM Total"] = memory[1] if memory and len(memory) > 2 else unavailable
        data["RAM Used"] = memory[2] if memory and len(memory) > 2 else unavailable
        pci = run(["lspci"])
        data["GPU"] = (next((line for line in pci.splitlines()
                             if any(kind in line.lower()
                                    for kind in ("vga", "3d", "display"))), "N/A")
                       if pci is not None else unavailable)
        driver = run(["lspci", "-k"])
        data["GPU Driver"] = (next((line.partition(":")[2].strip()
                                    for line in driver.splitlines()
                                    if "kernel driver in use:" in line.lower()), "N/A")
                              if driver is not None else unavailable)
        disk_text = run(["df", "-h", "/"])
        disk = disk_text.splitlines() if disk_text is not None else []
        data["Disk Usage"] = disk[1] if len(disk) > 1 else unavailable
        services = run(["systemctl", "list-units", "--state=running",
                        "--no-legend", "--no-pager"])
        data["Active Services"] = (f"{len(services.splitlines())} running"
                                   if services is not None else unavailable)
        packages = run(["pacman", "-Q"])
        data["Installed Packages"] = (f"{len(packages.splitlines())} packages"
                                      if packages is not None else unavailable)
        yay = run(["yay", "--version"])
        data["yay Version"] = ((yay.splitlines() or ["N/A"])[0]
                               if yay is not None else unavailable)
        journal = run(["journalctl", "-p", "err", "--since", "24 hours ago",
                       "--no-pager", "-q"])
        data["Journal Errors (24h)"] = ("\n".join(journal.splitlines()[-5:])
                                        if journal is not None else unavailable)
        failed = run(["systemctl", "--failed", "--no-legend", "--no-pager"])
        data["Failed Services"] = ("\n".join(failed.splitlines()[:5]) or "none"
                                   if failed is not None else unavailable)
        interfaces = run(["ip", "-brief", "addr"])
        data["Network Interfaces"] = ("\n".join(interfaces.splitlines()[:6])
                                      if interfaces is not None else unavailable)
        data["Collection Status"] = "PARTIAL" if errors else "COMPLETE"
        data["Collection Errors"] = "\n".join(errors) if errors else "None"

        self._diag_command_results = command_results
        self._diag_data = data
        GLib.idle_add(self._render_diag_cards, spinner_lbl, data)

    def _render_diag_cards(self, spinner_lbl, data: dict):
        self._diag_box.remove(spinner_lbl)

        sections = {
            "🖥️  System": ["OS", "Kernel", "Architecture", "Hostname", "Uptime"],
            "⚙️  Hardware": ["CPU", "CPU Cores", "RAM Total", "RAM Used", "GPU", "GPU Driver", "Disk Usage"],
            "📦  Software": ["Installed Packages", "yay Version", "Active Services"],
            "📡  Network": ["Network Interfaces"],
            "⚠️  Issues": ["Failed Services", "Journal Errors (24h)"],
            "Collection": ["Collection Status", "Collection Errors"],
        }

        for section_title, keys in sections.items():
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            card.add_css_class("diag-card")

            hdr = Gtk.Label(label=section_title)
            hdr.add_css_class("diag-section-title"); hdr.set_halign(Gtk.Align.START)
            card.append(hdr)

            sep = Gtk.Separator(); sep.add_css_class("dim-sep"); card.append(sep)

            for key in keys:
                val = data.get(key, "N/A")
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                row.set_margin_top(2)
                k_lbl = Gtk.Label(label=f"{key}:")
                k_lbl.add_css_class("diag-key")
                k_lbl.set_width_chars(22); k_lbl.set_halign(Gtk.Align.START)
                v_lbl = Gtk.Label(label=val or "N/A")
                v_lbl.add_css_class("diag-value"); v_lbl.set_halign(Gtk.Align.START)
                v_lbl.set_selectable(True); v_lbl.set_wrap(True)
                row.append(k_lbl); row.append(v_lbl)
                card.append(row)

            self._diag_box.append(card)

    @staticmethod
    def _redact_diagnostic_copy(value, known_values=()):
        """Return a recursively redacted copy without changing the source data."""
        import copy
        import ipaddress

        safe_values = sorted({item for item in known_values
                              if isinstance(item, str) and len(item) >= 3},
                             key=len, reverse=True)
        mac_pattern = re.compile(r"(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b")
        ipv4_pattern = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
        ipv6_pattern = re.compile(
            r"(?<![\w:])(?:[0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F]{0,4}(?![\w:])")

        def redact_text(text):
            for secret in safe_values:
                text = re.sub(rf"(?<![\w.-]){re.escape(secret)}(?![\w.-])",
                              "[REDACTED]", text, flags=re.IGNORECASE)
            text = mac_pattern.sub("[REDACTED MAC]", text)

            def redact_address(match):
                candidate = match.group(0)
                try:
                    address = ipaddress.ip_address(candidate)
                except ValueError:
                    return candidate
                return ("[REDACTED IP]" if address.is_private or address.is_loopback
                        or address.is_link_local else candidate)

            text = ipv4_pattern.sub(redact_address, text)
            return ipv6_pattern.sub(redact_address, text)

        def recurse(item):
            if isinstance(item, str):
                return redact_text(item)
            if isinstance(item, dict):
                return {recurse(key): recurse(val) for key, val in item.items()}
            if isinstance(item, list):
                return [recurse(val) for val in item]
            if isinstance(item, tuple):
                return tuple(recurse(val) for val in item)
            return item

        return recurse(copy.deepcopy(value))

    def _diagnostic_redaction_values(self):
        values = [self._diag_data.get("Hostname"), socket.gethostname()]
        try:
            import pwd
            values.append(pwd.getpwuid(os.getuid()).pw_name)
        except (ImportError, KeyError, OSError):
            pass
        for path in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
            try:
                with open(path, encoding="ascii") as machine_id_file:
                    values.append(machine_id_file.read(128).strip())
            except (OSError, UnicodeError):
                pass
        return values

    def _export_diagnostics(self, _):
        if not self._diag_data:
            self._term_write("Run a scan first before exporting.\n", "err"); return
        import datetime
        export_data = (self._redact_diagnostic_copy(
            self._diag_data, self._diagnostic_redaction_values())
                       if self._diag_redact.get_active() else self._diag_data.copy())
        fmt_idx = self._diag_fmt.get_selected()
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        home = os.path.expanduser("~")

        if fmt_idx == 0:     # Markdown
            ext = "md"; path = f"{home}/nexis-report-{ts}.md"
            lines = [f"# NEXIS Diagnostics Report\n*Generated: {datetime.datetime.now()}*\n"]
            sections = {
                "System": ["OS","Kernel","Architecture","Hostname","Uptime"],
                "Hardware": ["CPU","CPU Cores","RAM Total","RAM Used","GPU","GPU Driver","Disk Usage"],
                "Software": ["Installed Packages","yay Version","Active Services"],
                "Network": ["Network Interfaces"],
                "Issues": ["Failed Services","Journal Errors (24h)"],
            }
            for sec, keys in sections.items():
                lines.append(f"\n## {sec}\n")
                for k in keys:
                    v = export_data.get(k, "N/A")
                    lines.append(f"| **{k}** | `{v}` |")
            content = "\n".join(lines)
        elif fmt_idx == 1:   # Plain text
            ext = "txt"; path = f"{home}/nexis-report-{ts}.txt"
            lines = [f"NEXIS Diagnostics Report — {datetime.datetime.now()}\n{'='*60}"]
            for k, v in export_data.items():
                lines.append(f"{k:<28}{v}")
            content = "\n".join(lines)
        else:                # HTML
            ext = "html"; path = f"{home}/nexis-report-{ts}.html"
            import html as _html
            rows = "".join(
                f"<tr><td><b>{_html.escape(str(k))}</b></td>"
                f"<td><code>{_html.escape(str(v))}</code></td></tr>"
                for k, v in export_data.items()
            )
            content = (
                f"<!DOCTYPE html><html><head><meta charset='utf-8'>"
                f"<title>NEXIS Report</title>"
                f"<style>body{{font-family:monospace;background:#0d0f12;color:#e2e4e5;padding:2em}}"
                f"table{{border-collapse:collapse;width:100%}}"
                f"td{{padding:6px 12px;border-bottom:1px solid #1f2328}}"
                f"b{{color:#5eb3c7}}code{{color:#7fb069}}</style></head>"
                f"<body><h1>NEXIS Diagnostics Report</h1>"
                f"<p><i>{datetime.datetime.now()}</i></p>"
                f"<table>{rows}</table></body></html>"
            )

        try:
            with open(path, "w") as f:
                f.write(content)
            self._term_write(f"Report saved: {path}\n", "ok")
            self._log_history("system", f"Diagnostics exported ({ext.upper()})", path)
        except Exception as exc:
            self._term_write(f"Export failed: {exc}\n", "err")

    # =========================================================================
    # v9.0 — Backup via Timeshift before critical operations
    # =========================================================================
    def _try_timeshift_backup(self, reason: str, on_done):
        """Create a Timeshift snapshot if available, then call on_done()."""
        if not shutil.which("timeshift"):
            self._term_write("Timeshift not found — skipping backup.\n", "dim")
            on_done()
            return

        self._term_write(f"\n💾 Creating Timeshift snapshot before: {reason}\n", "info")
        cmd = ["sudo", "-A", "timeshift", "--create", "--comments", "NEXIS auto-backup", "--scripted"]
        self._term_write(f"$ {shlex.join(cmd)}\n", "cmd_echo")

        def done(ok):
            if ok:
                self._term_write("Snapshot created successfully.\n", "ok")
            else:
                self._term_write("Snapshot failed — continuing anyway.\n", "err")
            on_done()

        self._run_internal_command(cmd, on_done=done)

    # =========================================================================
    # v9.0 — Override/wrap key actions to add history + undo + task bar
    # =========================================================================
    def _on_fix_critical(self, fix, btn):
        """Run a Timeshift backup first, then execute the fix."""
        if not self._require_sudo(): return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        def do_fix():
            self._on_fix(fix, btn)
        self._try_timeshift_backup(fix["name"], do_fix)

    def _on_fix(self, fix, btn, confirmed=False):
        if not self._require_sudo(): return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        if fix.get("name") == "Advanced Cleanup":
            self._prepare_advanced_cleanup(fix, btn)
            return
        if fix.get("name") == "Fix: No Sound":
            self._run_no_sound_fix(fix, btn)
            return
        if fix.get("name") == "Clean Cache" and not confirmed:
            self._confirm_managed_action(
                "cache_cleanup",
                [os.path.expanduser("~/.cache/yay"), "/var/cache/pacman/pkg"],
                lambda: self._on_fix(fix, btn, confirmed=True))
            return
        btn.set_label("…")
        btn.remove_css_class("btn-fix"); btn.add_css_class("btn-fix-running")
        btn.set_sensitive(False)
        self._term_write(f"\n--- {fix['name']} ---\n", "info")
        self._show_task(f"Running: {fix['name']}")

        plan = self._internal_fix_plan(fix)

        def done(ok):
            btn.set_label("Run")
            btn.remove_css_class("btn-fix-running")
            btn.add_css_class("btn-fix"); btn.set_sensitive(True)

            # If this fix has a motherboard-specific tail step, pause here
            # and show a full-screen warning overlay before ever running it.
            if ok and fix.get("asus_step"):
                self._show_asus_step_warning(fix, btn)
            elif ok and fix.get("needs_reboot"):
                self._show_reboot_dialog(fix["name"])

        if plan is not None:
            commands, optional_indices = plan
            self._run_internal_command_sequence(
                commands, on_done=done,
                continue_on_failure_indices=optional_indices)
        else:
            btn.set_label("Run")
            btn.remove_css_class("btn-fix-running")
            btn.add_css_class("btn-fix")
            btn.set_sensitive(True)
            self._term_write(
                f"{fix.get('name', 'This fix')} has no safe internal command plan; "
                "no command was run.\n", "err")

    def _internal_fix_plan(self, fix):
        """Return argv commands and best-effort indices for supported simple fixes."""
        name = fix.get("name")
        plans = {
            "Fix Bluetooth": ([
                ["sudo", "-A", "systemctl", "enable", "--now", "bluetooth"],
                ["sudo", "-A", "rfkill", "unblock", "bluetooth"],
                ["sudo", "-A", "systemctl", "restart", "bluetooth"],
            ], set()),
            "Fix Wi-Fi": ([
                ["sudo", "-A", "systemctl", "restart", "NetworkManager"],
                ["sudo", "-A", "rfkill", "unblock", "wifi"],
                ["sudo", "-A", "systemctl", "enable", "NetworkManager"],
            ], set()),
            "Clean Cache": ([
                ["yay", "-Sc", "--sudoflags", "-A"],
            ], set()),
            "Full System Update": ([
                ["yay", "-Syu", "--noconfirm", "--sudoflags", "-A"],
            ], set()),
            "Fix: Boot Issues": ([
                ["sudo", "-A", "mkinitcpio", "-P"],
            ], set()),
            "Fix: Wrong Clock/Time": ([
                ["sudo", "-A", "timedatectl", "set-ntp", "true"],
                ["sudo", "-A", "systemctl", "enable", "--now", "systemd-timesyncd"],
                ["timedatectl", "status"],
            ], set()),
            "Fix: Printer Not Working": ([
                ["sudo", "-A", "pacman", "-S", "--needed", "--noconfirm",
                 "cups", "cups-filters"],
                ["sudo", "-A", "systemctl", "enable", "--now", "cups"],
            ], {0}),
            "Install TLP (Battery)": ([
                ["sudo", "-A", "pacman", "-S", "--needed", "--noconfirm",
                 "tlp", "tlp-rdw"],
                ["sudo", "-A", "systemctl", "enable", "--now", "tlp"],
                ["sudo", "-A", "systemctl", "enable", "--now", "NetworkManager-dispatcher"],
            ], {0}),
            "Install auto-cpufreq": ([
                ["yay", "-S", "--needed", "--noconfirm", "auto-cpufreq",
                 "--sudoflags", "-A"],
                ["sudo", "-A", "auto-cpufreq", "--install"],
            ], set()),
        }
        for commands, _optional_indices in plans.values():
            for index, command in enumerate(commands):
                if command and command[0] == "yay":
                    commands[index] = self._yay_noninteractive_argv(command[1:])
        return plans.get(name)

    def _prepare_advanced_cleanup(self, fix, btn):
        """Collect exact removal targets before confirming advanced cleanup."""
        self._running = True
        self.term_input.set_sensitive(False)
        btn.set_label("…"); btn.set_sensitive(False)
        self._term_write("\nChecking orphan packages before cleanup…\n", "info")

        def worker():
            try:
                result = subprocess.run(
                    ["pacman", "-Qdtq"], capture_output=True, text=True,
                    timeout=10, check=False)
                if result.returncode != 0:
                    raise RuntimeError(
                        f"pacman orphan query failed with status {result.returncode}")
                packages = sorted(set(result.stdout.split()))
                if any(not re.fullmatch(r"[A-Za-z0-9@._+:-]+", package)
                       for package in packages):
                    raise ValueError("pacman returned an invalid orphan package target")
                thumbnails = sorted(
                    __import__("glob").glob(os.path.expanduser("~/.cache/thumbnails/*")))
                GLib.idle_add(
                    self._advanced_cleanup_preflight_done, fix, btn, packages, thumbnails, "")
            except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as exc:
                GLib.idle_add(
                    self._advanced_cleanup_preflight_done, fix, btn, [], [], str(exc))

        self._start_tracked_worker(worker, name="nexis-cleanup-preflight")

    def _advanced_cleanup_preflight_done(self, fix, btn, packages, thumbnails, error):
        self._running = False
        self.term_input.set_sensitive(True)
        if error:
            self._term_write(f"Advanced cleanup stopped: {error}; no cleanup was run.\n", "err")
            btn.set_label("Run"); btn.add_css_class("btn-fix"); btn.set_sensitive(True)
            btn.remove_css_class("btn-fix-running")
            return False

        targets = ["/var/cache/pacman/pkg", os.path.expanduser("~/.cache/yay"),
                   "Journal logs (retain last 100 MiB)"]
        targets.extend(f"Pacman package: {package}" for package in packages)
        targets.extend(thumbnails)

        def confirmed():
            commands = [
                ["sudo", "-A", "pacman", "-Sc", "--noconfirm"],
            ]
            optional = set()
            if packages:
                optional.add(len(commands))
                commands.append(["sudo", "-A", "pacman", "-Rns", "--noconfirm",
                                 "--", *packages])
            commands.append(self._yay_noninteractive_argv(["-Sc"]))
            commands.append(["sudo", "-A", "journalctl", "--vacuum-size=100M"])
            if thumbnails:
                optional.add(len(commands))
                commands.append(["rm", "-rf", "--", *thumbnails])

            btn.set_label("…"); btn.remove_css_class("btn-fix")
            btn.add_css_class("btn-fix-running"); btn.set_sensitive(False)
            self._show_task("Advanced cleanup")

            def done(success):
                btn.set_label("Run"); btn.remove_css_class("btn-fix-running")
                btn.add_css_class("btn-fix"); btn.set_sensitive(True)
                self._term_write(
                    "Advanced cleanup finished.\n" if success else
                    "Advanced cleanup stopped after a command failed; inspect results before retrying.\n",
                    "ok" if success else "err")

            self._run_internal_command_sequence(
                commands, on_done=done, continue_on_failure_indices=optional)

        self._confirm_managed_action(
            "advanced_cleanup", targets, confirmed,
            on_cancel=lambda: self._reset_advanced_cleanup_button(btn))
        return False

    @staticmethod
    def _reset_advanced_cleanup_button(btn):
        btn.set_label("Run")
        btn.remove_css_class("btn-fix-running")
        btn.add_css_class("btn-fix")
        btn.set_sensitive(True)

    def _run_no_sound_fix(self, fix, btn):
        btn.set_label("…"); btn.remove_css_class("btn-fix")
        btn.add_css_class("btn-fix-running"); btn.set_sensitive(False)
        self._term_write(f"\n--- {fix['name']} ---\n", "info")

        def finish(success):
            btn.set_label("Run"); btn.remove_css_class("btn-fix-running")
            btn.add_css_class("btn-fix"); btn.set_sensitive(True)
            self._term_write(
                "Audio service restart completed.\n" if success else
                "Could not restart PipeWire or PulseAudio.\n",
                "ok" if success else "err")

        def try_pulseaudio():
            fallback_commands = [["pulseaudio", "--kill"], ["pulseaudio", "--start"]]
            self._run_internal_command_sequence(
                fallback_commands, on_done=finish,
                continue_on_failure_indices={0})

        def packages_done(_package_ok):
            pipewire = ["systemctl", "--user", "restart", "pipewire",
                        "pipewire-pulse", "wireplumber"]
            self._run_internal_command_fallback(
                [pipewire], on_done=lambda ok: finish(True) if ok else try_pulseaudio())

        package_install = [
            "sudo", "-A", "pacman", "-S", "--needed", "--noconfirm",
            "pipewire", "pipewire-pulse", "pipewire-alsa", "wireplumber",
        ]
        self._run_internal_command_sequence(
            [package_install], on_done=packages_done,
            continue_on_failure_indices={0})

    def _show_asus_step_warning(self, fix, btn):
        """Full-screen overlay — pauses the fix before the ASUS-only IRQ step."""
        overlay = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        overlay.set_valign(Gtk.Align.FILL)
        overlay.set_halign(Gtk.Align.FILL)
        overlay.set_hexpand(True)
        overlay.set_vexpand(True)
        overlay.set_size_request(1, 1)
        overlay.add_css_class("driver-warn-backdrop")

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.add_css_class("driver-warn-card")
        card.set_halign(Gtk.Align.CENTER); card.set_valign(Gtk.Align.CENTER)
        card.set_size_request(480, -1)

        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title_row.add_css_class("driver-warn-title-row")
        warn_icon = Gtk.Label(label="⚠️")
        warn_icon.add_css_class("driver-warn-icon")
        title_lbl = Gtk.Label(label="Motherboard-Specific Step")
        title_lbl.add_css_class("driver-warn-title")
        title_row.append(warn_icon); title_row.append(title_lbl)
        card.append(title_row)

        body_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body_box.add_css_class("driver-warn-body")
        lines = [
            ("The remaining step changes an IRQ setting (enable_msi) that "
             "is only safe on ASUS motherboards.",
             "driver-warn-line"),
            ("Running it on a different brand can cause new audio problems "
             "instead of fixing them.",
             "driver-warn-line-red"),
            ("Only continue if you are certain you are on an ASUS board.",
             "driver-warn-line"),
        ]
        for text, css in lines:
            lbl = Gtk.Label(label=text)
            lbl.add_css_class(css)
            lbl.set_wrap(True); lbl.set_halign(Gtk.Align.START)
            lbl.set_xalign(0)
            body_box.append(lbl)
        card.append(body_box)

        sep = Gtk.Separator(); sep.add_css_class("driver-warn-sep")
        card.append(sep)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        btn_row.add_css_class("driver-warn-btn-row")

        skip_btn = Gtk.Button(label="Skip — not ASUS")
        skip_btn.add_css_class("driver-warn-cancel-btn")
        skip_btn.set_hexpand(True)

        continue_btn = Gtk.Button(label="Continue — I'm on ASUS")
        continue_btn.add_css_class("driver-warn-proceed-btn")
        continue_btn.set_hexpand(True)

        btn_row.append(skip_btn)
        btn_row.append(continue_btn)
        card.append(btn_row)

        overlay.append(card)
        self._stack_overlay.add_overlay(overlay)

        def on_skip(_):
            self._stack_overlay.remove_overlay(overlay)
            self._term_write(
                f"Skipped ASUS-only step — not an ASUS motherboard.\n", "dim"
            )
            if fix.get("needs_reboot"):
                self._show_reboot_dialog(fix["name"])

        def on_continue(_):
            self._stack_overlay.remove_overlay(overlay)
            self._run_asus_step(fix, btn)

        skip_btn.connect("clicked", on_skip)
        continue_btn.connect("clicked", on_continue)

    def _run_asus_step(self, fix, btn):
        self._term_write(
            "The ASUS IRQ step has no safe structured executor yet; "
            "no system change was made.\n", "err")

    def _show_reboot_dialog(self, fix_name):
        reboot_text = (
            f"“{fix_name}” finished successfully, but the changes "
            "will only take effect after a restart.\n\n"
            "Restart now?"
        )
        dlg = Adw.AlertDialog.new("Restart Required", "")
        dlg.set_extra_child(self._selectable_popup_text(reboot_text))
        dlg.add_response("later",   "Later")
        dlg.add_response("restart", "Restart Now")
        dlg.set_response_appearance("restart", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_default_response("later")
        dlg.set_close_response("later")
        dlg.connect("response", self._on_reboot_dialog_response)
        self._present_modal_popup(dlg)

    def _on_reboot_dialog_response(self, dlg, response):
        if response != "restart":
            return
        if not self._require_sudo(): return
        self._term_write("\nRestarting system now...\n", "info")
        self._term_write("$ sudo reboot -f\n", "cmd_echo")
        self._run_internal_command(["sudo", "-A", "reboot", "-f"])

    def _on_advanced_fix(self, steps, btn):
        if not self._require_sudo(): return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        diagnostic_plan = (
            "wifi" if steps is WIFI_FIX_STEPS else
            "bluetooth" if steps is BT_FIX_STEPS else None)
        prepared_steps = list(steps)
        orphan_index = next((i for i, step in enumerate(prepared_steps)
                             if "pacman -Rns --noconfirm $(pacman -Qdtq)" in step), None)
        thumbnail_index = next((i for i, step in enumerate(prepared_steps)
                                if "rm -rf ~/.cache/thumbnails/*" in step), None)
        managed_targets = []
        if orphan_index is not None:
            try:
                result = subprocess.run(["pacman", "-Qdtq"], capture_output=True,
                                        text=True, timeout=10)
            except (OSError, subprocess.SubprocessError) as exc:
                self._term_write(f"Could not safely list orphan packages: {exc}\n", "err")
                return
            if result.returncode != 0:
                self._term_write(
                    f"Could not safely list orphan packages (exit {result.returncode}); "
                    "no packages were removed.\n", "err")
                return
            packages = sorted(set(result.stdout.split()))
            if any(not re.fullmatch(r"[A-Za-z0-9@._+:-]+", package)
                   for package in packages):
                self._term_write("Pacman returned an invalid package target; no packages were removed.\n", "err")
                return
            if packages:
                import shlex
                prepared_steps[orphan_index] = (
                    "sudo pacman -R --noconfirm -- "
                    + " ".join(shlex.quote(package) for package in packages))
                managed_targets.extend(f"Pacman package: {package}" for package in packages)
            else:
                prepared_steps[orphan_index] = "echo 'No orphan packages to remove.'"
        if thumbnail_index is not None:
            import glob, shlex
            thumbnail_paths = sorted(glob.glob(os.path.expanduser("~/.cache/thumbnails/*")))
            if thumbnail_paths:
                prepared_steps[thumbnail_index] = "rm -rf -- " + " ".join(
                    shlex.quote(path) for path in thumbnail_paths)
                managed_targets.extend(thumbnail_paths)
            else:
                prepared_steps[thumbnail_index] = "echo 'No thumbnail cache files to remove.'"
        if managed_targets:
            self._confirm_managed_action(
                "advanced_cleanup", managed_targets,
                lambda: self._launch_advanced_fix(prepared_steps, btn))
            return
        self._launch_advanced_fix(prepared_steps, btn, diagnostic_plan)

    def _launch_advanced_fix(self, steps, btn, diagnostic_plan=None):
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err")
            return
        btn.set_label("Running…"); btn.set_sensitive(False)
        self._switch_tab("main")
        self._show_task(f"Advanced fix: {btn.get_label()}")
        if diagnostic_plan == "wifi":
            self._run_advanced_diagnostic_commands(self._wifi_diagnostic_commands(), btn)
            return
        if diagnostic_plan == "bluetooth":
            self._run_advanced_diagnostic_commands(self._bluetooth_diagnostic_commands(), btn)
            return
        btn.set_label("Run")
        btn.set_sensitive(True)
        self._term_write(
            "This advanced fix has no safe structured command plan; "
            "no command was run.\n", "err")

    @staticmethod
    def _wifi_diagnostic_commands():
        return [
            ["ip", "-brief", "addr"],
            ["lspci", "-nn"],
            ["systemctl", "status", "NetworkManager", "--no-pager"],
            ["sudo", "-A", "systemctl", "restart", "NetworkManager"],
            ["sudo", "-A", "nmcli", "radio", "wifi", "off"],
            ["sleep", "1"],
            ["sudo", "-A", "nmcli", "radio", "wifi", "on"],
            ["sudo", "-A", "rfkill", "unblock", "wifi"],
            ["sudo", "-A", "systemctl", "enable", "NetworkManager"],
            ["nmcli", "dev", "wifi", "list"],
            ["systemctl", "is-active", "NetworkManager"],
            ["rfkill", "list", "wifi"],
        ]

    @staticmethod
    def _bluetooth_diagnostic_commands():
        return [
            ["lsusb"],
            ["lspci", "-nn"],
            ["systemctl", "status", "bluetooth", "--no-pager"],
            ["sudo", "-A", "systemctl", "restart", "bluetooth"],
            ["sudo", "-A", "modprobe", "-r", "btusb"],
            ["sudo", "-A", "modprobe", "btusb"],
            ["sudo", "-A", "rfkill", "unblock", "bluetooth"],
            ["sudo", "-A", "systemctl", "enable", "bluetooth"],
            ["systemctl", "is-active", "bluetooth"],
            ["rfkill", "list", "bluetooth"],
            ["lsmod"],
        ]

    def _run_advanced_diagnostic_commands(self, commands, btn):
        def finished(_sequence_completed):
            btn.set_label("Run")
            btn.set_sensitive(True)
            self._term_write(
                "Diagnostic sequence finished; review the command results above.\n", "ok")

        self._run_internal_command_sequence(
            commands, on_done=finished,
            continue_on_failure_indices=set(range(len(commands))))

    def _on_toggle_service_v7(self, unit, btn, status_lbl):
        if not self._require_sudo(): return
        """v7 wrapper that adds undo support to service toggle."""
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return
        starting = btn.get_label() == "Start"
        action = "start" if starting else "stop"
        undo_action = "stop" if starting else "start"
        btn.set_label("…"); btn.set_sensitive(False)
        cmd = ["sudo", "-A", "systemctl", action, unit]
        undo_cmd = ["sudo", "-A", "systemctl", undo_action, unit]
        self._term_write(f"\n--- {action.capitalize()}ing {unit} ---\n", "info")
        self._term_write(f"$ {shlex.join(cmd)}\n", "cmd_echo")
        self._show_task(f"{action.capitalize()}ing {unit}")

        def done(ok):
            self._refresh_services_single(unit)
            if ok:
                self._push_undo(f"{action} {unit}", undo_cmd)

        self._run_internal_command(cmd, on_done=done)

    def _on_install_with_history(self, app, btn, reinstall=False):
        """Wraps _on_install to add history + undo + task bar + optional backup."""
        if not self._require_sudo(): return
        if not self.yay_ok:
            self._term_write("Install yay first!\n", "err"); return
        if self._running:
            self._term_write("[busy] finish current task first.\n", "err"); return

        def do_install():
            package_targets = self._validated_package_targets(
                [app.get("pkg"), *app.get("extra_pkgs", [])])
            if package_targets is None:
                self._term_write("Invalid package identifier; install was not started.\n", "err")
                return
            rbtn = self._app_reinstall_btns.get(app["pkg"])
            ubtn = self._app_uninstall_btns.get(app["pkg"])
            btn.set_label("…")
            for cls in ("btn-install", "btn-error", "btn-done"):
                btn.remove_css_class(cls)
            btn.add_css_class("btn-installing"); btn.set_sensitive(False)
            if self._widget_is_live(rbtn): rbtn.set_sensitive(False)
            if self._widget_is_live(ubtn): ubtn.set_sensitive(False)

            pkgs_str = " ".join(package_targets)
            cmd = self._yay_noninteractive_argv(["-S", *package_targets])
            label = f"Reinstalling {app['name']}" if reinstall else f"Installing {app['name']}"
            self._term_write(f"\n--- {label} ---\n", "info")
            self._term_write(f"$ {shlex.join(cmd)}\n", "cmd_echo")
            self._show_task(label)
            self._show_download_banner(label + "…", determinate=False)

            def done(ok):
                spinner = self._app_btns.get(app["pkg"] + "__spinner")
                if self._widget_is_live(spinner): spinner.stop(); spinner.set_visible(False)
                self._finish_download_banner(success=ok)
                if ok:
                    if self._widget_is_live(btn):
                        btn.set_label("Installed")
                        btn.remove_css_class("btn-installing")
                        btn.add_css_class("btn-done"); btn.set_sensitive(False)
                    if self._widget_is_live(rbtn): rbtn.set_visible(True); rbtn.set_sensitive(True)
                    if self._widget_is_live(ubtn): ubtn.set_visible(True); ubtn.set_sensitive(True)
                    self._push_undo(
                        f"Installed {app['name']}",
                        ["sudo", "-A", "pacman", "-Rns", "--noconfirm",
                         "--", *package_targets]
                    )
                elif self._widget_is_live(btn):
                    btn.set_label("Retry")
                    btn.remove_css_class("btn-installing")
                    btn.add_css_class("btn-error"); btn.set_sensitive(True)
                    if self._widget_is_live(rbtn): rbtn.set_sensitive(True)
                    if self._widget_is_live(ubtn): ubtn.set_sensitive(True)

            self._run_internal_command(cmd, on_done=done)

        do_install()

    # =========================================================================
    # About & Self-Uninstall
    # =========================================================================
    def _show_about_dialog(self, _):
        about_text = (
            f"Version:      {NEXIS_APP_VERSION}\n"
            "Developer:  yolarch / yolan\n"
            "Instagram:   @z7.nv\n"
            "License:      MIT\n"
            "Source:       https://github.com/yolarch/NEXIS_toolkit\n\n"
            "NEXIS installs apps, fixes system issues, manages\n"
            "GPU drivers, gaming tools, and more — all from\n"
            "a single GTK4 interface on CachyOS."
        )
        dlg = Adw.AlertDialog.new("NEXIS — CachyOS Toolkit", "")
        about_body = self._selectable_popup_text(about_text)
        # AlertDialog otherwise chooses a narrow default width, causing the
        # About copy to wrap into a tall, cramped column. Give this dialog a
        # comfortable reading width while still allowing GTK to shrink it when
        # the screen is smaller.
        about_body.set_size_request(420, -1)
        dlg.set_extra_child(about_body)
        dlg.add_response("close",     "Close")
        dlg.add_response("uninstall", "🗑  Uninstall NEXIS")
        dlg.set_response_appearance("uninstall", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_default_response("close")
        dlg.set_close_response("close")
        dlg.connect("response", self._on_about_response)
        self._present_modal_popup(dlg)

    def _on_about_response(self, dlg, response):
        if response != "uninstall":
            return
        # Confirmation dialog
        confirm_text = (
            "This will:\n"
            "  • Remove the NEXIS package  (pacman -Rns nexis)\n"
            "  • Delete  /usr/lib/nexis/nexis.py  and all copies found on the system\n"
            "  • Delete  /usr/share/icons/.../nexis.png\n"
            "  • Delete  /usr/share/applications/nexis.desktop\n"
            "  • Delete  /usr/bin/nexis\n"
            "  • If Nexis Recovery is installed: remove its bootloader menu "
            "entry, EFI files, and systemd services too\n\n"
            "The app will close itself when done.\n"
            "This cannot be undone."
        )
        confirm = Adw.AlertDialog.new("Uninstall NEXIS?", "")
        confirm.set_extra_child(self._selectable_popup_text(confirm_text))
        confirm.add_response("cancel",    "Cancel")
        confirm.add_response("confirmed", "Yes, Uninstall")
        confirm.set_response_appearance("confirmed", Adw.ResponseAppearance.DESTRUCTIVE)
        confirm.set_default_response("cancel")
        confirm.set_close_response("cancel")
        confirm.connect("response", self._on_uninstall_confirmed)
        self._present_modal_popup(confirm)

    def _on_uninstall_confirmed(self, dlg, response):
        if response != "confirmed":
            return

        def proceed():
            self._switch_tab("main")
            self._term_write("\n--- Uninstalling NEXIS ---\n", "info")
            self._term_write("Building uninstall script and launching in terminal…\n", "info")
            self._do_self_uninstall()

        if self.sudo_ok:
            proceed()
        else:
            self._show_sudo_required_overlay()

    def _do_self_uninstall(self):
        """
        Build a single self-contained bash -c one-liner and hand it directly
        to an independent terminal.  The entire removal command is baked into
        the terminal's argv BEFORE NEXIS closes, so even if NEXIS's process dies
        mid-uninstall the terminal keeps running without ever asking NEXIS for
        the next instruction.
        """
        askpass  = self._askpass_path
        shim_dir = os.path.expanduser("~/.cache/nexis-sudo-shim")
        import shlex
        recovery_cleanup = r'''import json, os, re, shutil, subprocess
p="/usr/lib/nexis/recovery-install.json"
try:
    with open(p, encoding="utf-8") as f: m=json.load(f)
except Exception: m={}
def valid_manifest(m):
    loader=m.get("loader"); mount=m.get("efi_mount")
    entry=m.get("boot_entry_path"); core=m.get("efi_core_path")
    if loader not in ("limine","grub","systemd-boot") or mount not in ("/efi","/boot/efi","/boot"):
        return None
    if not all(isinstance(v,str) and v.startswith("/") and "\x00" not in v
               for v in (entry,core)):
        return None
    if os.path.normpath(entry)!=entry or core != os.path.join(mount,"EFI","nexis","nexis-core"):
        return None
    if loader=="grub":
        if entry!="/etc/grub.d/40_custom" or m.get("grub_config_path") not in ("/boot/grub/grub.cfg","/boot/grub2/grub.cfg"): return None
    elif loader=="systemd-boot":
        if entry not in {os.path.join(b,"loader","entries","nexis-recovery.conf")
                         for b in (mount,"/boot","/efi","/boot/efi")}: return None
    else:
        allowed=("/boot/limine.conf","/boot/limine/limine.conf","/limine/limine.conf","/limine.conf",
                 os.path.join(mount,"EFI","LIMINE","limine.conf"),os.path.join(mount,"EFI","limine","limine.conf"),os.path.join(mount,"EFI","BOOT","limine.conf"))
        if entry not in allowed: return None
    return m
m=valid_manifest(m) or {}
loader=m.get("loader"); entry=m.get("boot_entry_path")
def strip_marked(path):
    try:
        with open(path, encoding="utf-8") as f: text=f.read()
        text,count=re.subn(r"(?ms)^# NEXIS-RECOVERY-BEGIN\n.*?^# NEXIS-RECOVERY-END\n?", "", text)
        if not count: return False
        with open(path, "w", encoding="utf-8") as f: f.write(text.rstrip()+"\n")
        return True
    except OSError: return False
if loader == "limine" and entry: strip_marked(entry)
elif loader == "grub":
    strip_marked("/etc/grub.d/40_custom")
    cfg=m.get("grub_config_path", "/boot/grub/grub.cfg")
    if cfg in ("/boot/grub/grub.cfg", "/boot/grub2/grub.cfg"):
        subprocess.run(["grub-mkconfig", "-o", cfg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
elif loader == "systemd-boot" and entry:
    try: os.unlink(entry)
    except OSError: pass
if not m:
    # Manifest missing/invalid: a boot-menu entry pointing at services that are
    # about to be deleted would be left behind. Remove only entries that carry
    # Nexis' own marker, or the nexis-recovery.conf file itself.
    cands=["/boot/limine.conf","/boot/limine/limine.conf","/limine/limine.conf","/limine.conf"]
    for b in ("/efi","/boot/efi","/boot"):
        if not os.path.ismount(b): continue
        cands+=[os.path.join(b,"EFI","LIMINE","limine.conf"),os.path.join(b,"EFI","limine","limine.conf"),
                os.path.join(b,"EFI","BOOT","limine.conf")]
        sd=os.path.join(b,"loader","entries","nexis-recovery.conf")
        if os.path.isfile(sd) and not os.path.islink(sd):
            try: os.unlink(sd)
            except OSError: pass
    for c in dict.fromkeys(cands):
        if os.path.isfile(c) and not os.path.islink(c): strip_marked(c)
    if os.path.isfile("/etc/grub.d/40_custom") and strip_marked("/etc/grub.d/40_custom"):
        for cfg in ("/boot/grub/grub.cfg","/boot/grub2/grub.cfg"):
            if os.path.isfile(cfg):
                subprocess.run(["grub-mkconfig","-o",cfg],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                break
efi=m.get("efi_core_path", "")
def remove_efi_core(path):
    # The manifest is treated as untrusted input.  Remove the recovery
    # directory only when its resolved location remains directly beneath the
    # recorded EFI root; this rejects symlink/path-traversal escape attempts.
    try:
        target=os.path.normpath(path)
        recovery_dir=os.path.dirname(target)
        efi_root=os.path.dirname(os.path.dirname(recovery_dir))
        expected=os.path.join(efi_root, "EFI", "nexis", "nexis-core")
        if target != expected:
            return
        real_root=os.path.realpath(efi_root)
        real_dir=os.path.realpath(recovery_dir)
        if os.path.commonpath((real_root, real_dir)) != real_root:
            return
        if real_dir != os.path.join(real_root, "EFI", "nexis"):
            return
        # rmtree refuses a symlink root; reject it explicitly for clarity.
        if os.path.islink(recovery_dir) or os.path.islink(target):
            return
        shutil.rmtree(recovery_dir)
    except (OSError, ValueError):
        pass
remove_efi_core(efi)
for unit in ("nexis-plasma-watch.service", "nexis-plasma-recovery.service", "nexis-recovery.service", "nexis-recovery-tty.service", "nexis-recovery-boot-failure.service"):
    subprocess.run(["systemctl", "stop", unit], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["systemctl", "disable", unit], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try: os.unlink("/usr/lib/systemd/system/"+unit)
    except OSError: pass
subprocess.run(["systemctl", "daemon-reload"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
subprocess.run(["rm", "-rf", "/var/log/nexis-recovery", "/var/lib/nexis-recovery"], check=False)
'''
        recovery_cleanup_cmd = "sudo python3 -c " + shlex.quote(recovery_cleanup)

        # ── One-liner: every step separated by " && " or "; " so the shell
        #    executes them sequentially from its own memory, not from WIT. ──────
        one_liner = (
            f"export SUDO_ASKPASS='{askpass}'; "
            f'export PATH="{shim_dir}:$PATH"; '
            "echo ''; "
            "echo '========================================';"
            "echo '  NEXIS Self-Uninstall';"
            "echo '========================================';"
            "echo '';"
            # 1. pacman remove
            "echo '[1/7] Removing NEXIS package...';"
            "sudo pacman -Rns --noconfirm nexis 2>/dev/null || true;"
            # 2. Remove known nexis.py locations only — never search the whole filesystem
            "echo '[2/7] Removing NEXIS files...';"
            "sudo rm -f /usr/bin/nexis.py 2>/dev/null || true;"
            "sudo rm -f /usr/local/bin/nexis.py 2>/dev/null || true;"
            "sudo rm -f /opt/nexis/nexis.py 2>/dev/null || true;"
            "sudo rm -rf ~/.local/share/nexis 2>/dev/null || true;"
            # 3. icon — restrict to exact known path only
            "echo '[3/7] Removing icon...';"
            "sudo rm -f /usr/share/icons/hicolor/256x256/apps/nexis.png 2>/dev/null || true;"
            "sudo rm -f /usr/share/icons/hicolor/128x128/apps/nexis.png 2>/dev/null || true;"
            # 4. desktop entry + launcher
            "echo '[4/7] Removing desktop entry and /usr/bin/nexis...';"
            "sudo rm -f /usr/share/applications/nexis.desktop /usr/bin/nexis 2>/dev/null || true;"
            # 5. Remove only the boot entry and EFI files named in the manifest.
            "echo '[5/7] Removing Nexis Recovery boot entry and services...';"
            f"{recovery_cleanup_cmd};"
            # 6. Remove system nexis-core (root-owned copy — covers both
            #    the app itself and the recovery engine, since they
            #    share this path)
            "echo '[6/7] Removing system nexis-core...';"
            "sudo rm -rf /usr/lib/nexis 2>/dev/null || true;"
            # 7. refresh caches
            "echo '[7/7] Updating caches...';"
            "sudo gtk-update-icon-cache /usr/share/icons/hicolor/ 2>/dev/null || true;"
            "update-desktop-database ~/.local/share/applications 2>/dev/null || true;"
            "echo '';"
            "echo '========================================';"
            "echo '  NEXIS cleanup attempt finished — review any errors above.';"
            "echo '========================================';"
            "echo '';"
            "echo 'This window will close in 5 seconds...';"
            "sleep 5"
        )

        # ── Terminal list — each receives ["terminal", <hold-flag>, "bash", "-c", one_liner]
        #    so the full command lives in the terminal's own argv from launch. ──
        def _make_cmd(term: str) -> list:
            if term == "konsole":
                return ["konsole", "--hold", "-e", "bash", "-c", one_liner]
            if term == "alacritty":
                return ["alacritty", "-e", "bash", "-c", one_liner]
            if term == "kitty":
                return ["kitty", "bash", "-c", one_liner]
            if term == "xterm":
                return ["xterm", "-hold", "-e", "bash", "-c", one_liner]
            if term == "xfce4-terminal":
                return ["xfce4-terminal", "--hold", "-x", "bash", "-c", one_liner]
            if term == "gnome-terminal":
                return ["gnome-terminal", "--wait", "--", "bash", "-c", one_liner]
            return []

        preferred = ["konsole", "alacritty", "kitty", "xterm", "xfce4-terminal", "gnome-terminal"]

        launched = False
        for term in preferred:
            if not shutil.which(term):
                continue
            term_cmd = _make_cmd(term)
            try:
                subprocess.Popen(
                    term_cmd,
                    start_new_session=True,   # fully detached from WIT's session
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                launched = True
                self._term_write(f"Launched in {term} — NEXIS will close now.\n", "ok")
                break
            except Exception as exc:
                self._term_write(f"Could not launch {term}: {exc}\n", "dim")

        if not launched:
            self._term_write(
                "No terminal emulator found!\n"
                "Run this manually in a terminal:\n"
                f"  bash -c \"{one_liner}\"\n", "err"
            )
            return

        # Close WIT — the external terminal carries on independently
        GLib.timeout_add_seconds(1, self._quit_app)

    def _quit_app(self):
        self.get_application().quit()
        return False


# ─── Entry ───────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import atexit, sys, shutil as _shutil
    _askpass = os.path.expanduser("~/.cache/nexis-askpass.sh")
    _shim_dir = os.path.expanduser("~/.cache/nexis-sudo-shim")
    def _cleanup():
        try:
            if os.path.exists(_askpass):
                # Overwrite with zeros before deleting
                with open(_askpass, "w") as f:
                    f.write("#!/bin/sh\necho ''\n")
                os.remove(_askpass)
        except Exception:
            pass
        try:
            if os.path.isdir(_shim_dir):
                _shutil.rmtree(_shim_dir)
        except Exception:
            pass
    atexit.register(_cleanup)

    # GTK 4.10+ deprecates widgets this app still (correctly) uses, such as
    # Gtk.ComboBoxText. Hide only those notices so the terminal stays readable.
    import warnings
    warnings.filterwarnings("ignore", message=r"Gtk\..* is deprecated")
    warnings.filterwarnings("ignore", message=r"Adw\..* is deprecated")

    app = NEXISApp()
    try:
        sys.exit(app.run(sys.argv))
    except KeyboardInterrupt:
        # Ctrl+C in the terminal: quit quietly instead of dumping a traceback.
        sys.exit(130)
