import subprocess
import time
import json

# Start workers in background (manual for test)
p = subprocess.Popen(['python', '-m', 'queuectl.main', 'worker', 'start', '--count=1'])

time.sleep(2)

# Enqueue
subprocess.run(['python', '-m', 'queuectl.main', 'enqueue', '{"id":"test1","command":"echo Hello"}'])

time.sleep(3)

# Status
result = subprocess.run(['python', '-m', 'queuectl.main', 'status'], capture_output=True, text=True)
print("Status:", result.stdout)

# Stop
subprocess.run(['python', '-m', 'queuectl.main', 'worker', 'stop'])

p.wait()