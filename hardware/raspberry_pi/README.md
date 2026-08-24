# Raspberry Pi benchmark environment

Final profiling targets a Raspberry Pi 5 (8 GB) with the official 27 W power supply and active
cooling. Record OS image, kernel, CPU governor, thread count, ONNX Runtime version, ambient
conditions, temperature, warm-up count, and raw timing samples for every benchmark.

Before the full model matrix, export the first MobileNetV3-Small model and perform an ARM/ONNX
smoke test. This is compatibility validation, not the final latency or energy experiment.

