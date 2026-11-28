# Parsa

Electrical Engineering (Electronics), Amirkabir University of Technology · Tehran  
[parsaPB.84@gmail.com](mailto:parsaPB.84@gmail.com) · [GitHub](https://github.com/parsa84-pb)

## Focus

- **Machine Learning & Vision / NLP:** PyTorch training and evaluation pipelines — CNN/ResNet architectures with attention, multi-model softmax ensembles, RNN sequence modeling, and out-of-distribution (OOD) / ablation analysis.
- **Full-Stack Systems:** Django REST Framework and Django Channels backends paired with React/TypeScript frontends for media processing and real-time inference workflows.
- **Digital Design & Embedded:** Synthesizable VHDL arithmetic hardware (IEEE 754 FPU) and bare-metal AVR (ATmega32) firmware using Timer1 interrupts and low-power Idle sleep scheduling.

## Selected Projects

| Project | Summary | Stack |
| :--- | :--- | :--- |
| [multimodal-ai-classifier](https://github.com/parsa84-pb/multimodal-ai-classifier) | Full-stack video frame and image classifier aggregating softmax predictions across ResNet50, EfficientNet-B0, and MobileNet-V3 with timestamped frame extraction and inference history. | PyTorch, Django REST, React, Ant Design, Docker |
| [Fashion-MNIST-MLP_ResNet-Evolution](https://github.com/parsa84-pb/Fashion-MNIST-MLP_ResNet-Evolution) | Architectural study on Fashion-MNIST (10k test set), progressing from Lightweight MLP (87.76%) and Pyramidal MLP (89.30%) to Pre-Activation ResNet + Squeeze-and-Excitation (95.20% accuracy, 0.9519 macro F1) with pruning stress tests. | PyTorch, Computer Vision |
| [BBCsports-text-rnn-classifier](https://github.com/parsa84-pb/BBCsports-text-rnn-classifier) | Benchmark of LSTM (3.29M params, 100.00% ID) vs. GRU (3.15M params, 99.11% ID) on BBCSport (737 docs, 5 classes) using pre-padding, temporal global max pooling, `MAX_LEN` ablation, and 30-sample OOD testing. | PyTorch, NLP |
| [ieee754-fpu-vhdl](https://github.com/parsa84-pb/ieee754-fpu-vhdl) | Modular, synthesizable IEEE 754 floating-point adder/subtractor, multiplier, and divider in VHDL with mantissa alignment, hardware rounding, corner-case handling, and testbenches. | VHDL, Xilinx ISE / ISim |
| [avr-parallel-led-controller](https://github.com/parsa84-pb/avr-parallel-led-controller) | Bare-metal ATmega32 4-port parallel LED controller comparing a 10 ms fixed-tick Timer1 loop against an event-driven variable-tick Idle-sleep scheduler, verified in Proteus. | Embedded C, AVR Assembly, Proteus |

## Core Stack

| Domain | Technologies |
| :--- | :--- |
| **AI / ML** | Python, PyTorch, ResNet / EfficientNet / MobileNet, LSTM / GRU, NumPy |
| **Backend & Web** | Django, Django REST Framework, Django Channels, React, TypeScript, Vite |
| **Hardware & Embedded** | VHDL, Xilinx ISE / ISim, Embedded C, AVR Assembly (ATmega32), Proteus |
| **Tooling** | Linux, Git, Docker |

## Activity

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/stats-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/stats-light.svg" />
    <img alt="GitHub Activity and Code Languages" src="assets/stats-light.svg" width="100%" />
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/activity-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/activity-light.svg" />
    <img alt="52-Week Contribution Heatmap" src="assets/activity-light.svg" width="100%" />
  </picture>
</p>
