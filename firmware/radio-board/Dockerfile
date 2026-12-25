# The compiler and SDK versions the firmware is built with.
FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    cmake ninja-build gcc-arm-none-eabi libnewlib-arm-none-eabi libstdc++-arm-none-eabi-newlib \
    gcc g++ libc6-dev python3 git ca-certificates && rm -rf /var/lib/apt/lists/*
RUN git clone -q --depth 1 --branch 2.3.1 https://github.com/raspberrypi/pico-sdk /opt/pico-sdk \
    && git -C /opt/pico-sdk submodule update -q --init --depth 1 lib/tinyusb
ENV PICO_SDK_PATH=/opt/pico-sdk
RUN git clone -q --depth 1 --branch 2.3.0 https://github.com/raspberrypi/picotool /tmp/picotool \
    && cmake -G Ninja -S /tmp/picotool -B /tmp/picotool/build -DPICOTOOL_NO_LIBUSB=1 \
        -DPICOTOOL_FLAT_INSTALL=1 -DCMAKE_BUILD_TYPE=Release > /dev/null \
    && cmake --build /tmp/picotool/build --target install > /dev/null && rm -rf /tmp/picotool
