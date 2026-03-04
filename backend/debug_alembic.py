
import sys
import io
from alembic.config import main

# Capture stdout/stderr
class Unbuffered(object):
   def __init__(self, stream):
       self.stream = stream
   def write(self, data):
       self.stream.write(data)
       self.stream.flush()
   def writelines(self, datas):
       self.stream.writelines(datas)
       self.stream.flush()
   def __getattr__(self, attr):
       return getattr(self.stream, attr)

sys.stdout = Unbuffered(sys.stdout)
sys.stderr = Unbuffered(sys.stderr)

print("Starting alembic upgrade...")
sys.argv = ["alembic", "upgrade", "head"]
try:
    main()
except SystemExit as e:
    print(f"Alembic exited with code: {e.code}")
except Exception as e:
    import traceback
    traceback.print_exc()
print("Finished alembic upgrade.")
