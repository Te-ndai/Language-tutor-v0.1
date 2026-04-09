from runtime.kernel import spawn, send, run_forever, processes

# Spawn two processes
p1 = spawn("chain: learner")
p2 = spawn("chain: ui")

# Send a test message to p1
send(p1, {"type": "test", "payload": "hello world"})

# Run the loop for a few ticks
run_forever(max_ticks=5)

# After run, show journal contents
print("\n--- Journal Contents ---")
from runtime.journal import replay
for event in replay():
    print(event)
