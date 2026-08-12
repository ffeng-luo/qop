
FROM debian:latest

RUN apt-get update && apt-get install -y \
  build-essential \
  libgmp-dev \
  python3 \
  python3-pip \
  python3-venv \
  zip

COPY requirements.txt .
RUN pip3 install -r requirements.txt --break-system-packages

# Create folder to store the relevant folders
RUN mkdir superstack
COPY evm superstack/evm
COPY evmopt superstack/evmopt 
COPY wasm superstack/wasm 
COPY superstack.py superstack/superstack.py
COPY benchmarks superstack/benchmarks
COPY scripts superstack/scripts

RUN mkdir superstack/tmp

WORKDIR /superstack