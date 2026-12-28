# C++ motorunun derleme ve test ortami. Yerelde derleyici gerekmez, CI ile ayni ortam kullanilir.
FROM ubuntu:24.04
ARG ORT_VERSION=1.23.2
RUN apt-get update && apt-get install -y --no-install-recommends \
      g++ cmake ninja-build make ca-certificates curl libeigen3-dev \
      libopencv-core-dev libopencv-imgproc-dev libopencv-imgcodecs-dev libopencv-videoio-dev \
      nlohmann-json3-dev catch2 \
    && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL "https://github.com/microsoft/onnxruntime/releases/download/v${ORT_VERSION}/onnxruntime-linux-x64-${ORT_VERSION}.tgz" \
    | tar -xz -C /opt && mv "/opt/onnxruntime-linux-x64-${ORT_VERSION}" /opt/onnxruntime \
    && echo /opt/onnxruntime/lib > /etc/ld.so.conf.d/ort.conf && ldconfig
WORKDIR /src
