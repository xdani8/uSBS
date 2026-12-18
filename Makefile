ELF_DIR ?= ./elf
#ELF_DIR ?= ./Ground-truth-Benchmark/fw
IMAGE = usbs

.PHONY: build run

build:
	docker build -t $(IMAGE) $(shell pwd)

run: build
	mkdir -p $(ELF_DIR)
	docker run --rm  -it \
	  -v $(abspath $(ELF_DIR)):/elf \
	  -v $(abspath $(shell pwd)/usbs):/root/usbs \
	  $(IMAGE):latest
