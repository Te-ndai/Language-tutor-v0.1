from runtime.kernel import spawn, send, run_forever
from runtime.journal import verify_chain

# Run a short sequence
p1 = spawn("chain: learner")
send(p1, {"type": "test", "payload": "hash me"})
run_forever(max_ticks=3)

# Check chain
print("Journal chain valid:", verify_chain())

# Show events with hashes
print("\n--- Journal with Hashes ---")
from runtime.journal import replay
for event in replay():
    print(f"Event: {event['type']}, Hash: {event['__hash'][:8]}...")
