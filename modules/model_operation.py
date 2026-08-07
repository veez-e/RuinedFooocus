import threading


# Comfy model loads, sampling, and the local prompt LLM all share GPU memory.
# Holding one re-entrant lock prevents an enhancer request from unloading a
# model while the background generation worker is using it.
model_operation_lock = threading.RLock()
