"""Entry point: the window, or the engine child process (--engine)."""
import sys

VERSION = "1.1.0"


def main():
    from .engine import ENGINE_FLAG
    if len(sys.argv) > 1 and sys.argv[1] == ENGINE_FLAG:
        from .engine import child_main
        child_main()
        return
    if len(sys.argv) > 2 and sys.argv[1] == "--install-lang":
        # run by the installer: the setup language becomes the window language, unless one was chosen before
        from . import config
        s = config.load()
        if not s.get("ui_lang") and sys.argv[2] in ("ar", "en"):
            s["ui_lang"] = sys.argv[2]
            config.save(s)
        return
    if len(sys.argv) > 1 and sys.argv[1] == "--accept-terms":
        # run by the setup file after its agreement page: not asked again at first start
        from . import terms
        terms.record(by=sys.argv[2] if len(sys.argv) > 2 else "setup")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        from .selftest import run
        sys.exit(run())
    from .gui.app import run
    sys.exit(run())


if __name__ == "__main__":
    main()
