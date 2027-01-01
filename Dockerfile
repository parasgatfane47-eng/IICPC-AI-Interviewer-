FROM ollama/ollama:0.40.26@sha256:668c3d617fb5909328accbb74eb435e2fde5573a6b8227636c6d90fa0abf52b5 AS inference
FROM python:3.11.18-trixie@sha256:451ded09f0f625f8e484ce55d0652460361878e613687bd20609d83e1f3d888e
COPY --from=inference /bin/ollama /usr/bin/ollama
COPY --from=inference /usr/lib/ollama/ /usr/lib/ollama/
ENV OLLAMA_MODELS=/opt/models OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 \
    OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 PYTHONDONTWRITEBYTECODE=1 \
    NVIDIA_DRIVER_CAPABILITIES=compute,utility NVIDIA_VISIBLE_DEVICES=all \
    LD_LIBRARY_PATH=/usr/local/nvidia/lib:/usr/local/nvidia/lib64
WORKDIR /app
COPY services/local_model.py services/local_model.py
RUN git --version && python services/local_model.py bake
COPY copilot.py starter_base.py day9_adapter.py ranking.py ./
COPY services/ ./services/

# The harness writes requests to standard input and reads replies from
# standard output. There is no network at run time, and the candidate data
# is mounted read-only at /data.
ENTRYPOINT ["python", "-u", "/app/copilot.py", "--engine", "embedded"]
