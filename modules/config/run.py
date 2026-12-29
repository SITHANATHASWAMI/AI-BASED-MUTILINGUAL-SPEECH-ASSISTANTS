"""Root launcher — delegates to modules/run.py"""
import runpy, sys
sys.path.insert(0, __file__.rsplit("run.py", 1)[0])
runpy.run_path("modules/run.py", run_name="__main__")
