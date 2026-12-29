# The audit image, for linux/amd64 and linux/arm64. Build it with `make audit-image`.
# Debian packages come from one dated snapshot and sources from fixed commits.
# scripts/validate.py keeps using the KiCad 9.0.9 image, which exists for amd64 only.
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS base
# Backports are from an earlier date, the last with KiCad 9. Later ones have KiCad 10.
ARG SNAPSHOT=20261227T000000Z
ARG BACKPORTS=20261215T000000Z
RUN printf 'Acquire::Check-Valid-Until "false";\nAcquire::Retries "5";\n' > /etc/apt/apt.conf.d/99snapshot \
 && rm -f /etc/apt/sources.list.d/* && archive=http://snapshot.debian.org/archive \
 && printf 'deb %s trixie main\ndeb %s trixie-security main\ndeb %s trixie-backports main\n' \
      $archive/debian/$SNAPSHOT $archive/debian-security/$SNAPSHOT $archive/debian/$BACKPORTS > /etc/apt/sources.list \
 && apt-get update -qq && apt-get install -y --no-install-recommends ca-certificates

FROM base AS compiler
ARG JOBS=3
RUN apt-get install -y --no-install-recommends build-essential gfortran git ninja-build pkg-config \
      cmake=4.3.4-1~bpo13+1 cmake-data=4.3.4-1~bpo13+1 libopenblas-dev liblapack-dev
RUN printf '#!/bin/sh\n# fetch <owner/repo> <commit> <folder>\nset -e\ngit init -q "$3"\ncd "$3"\ngit fetch -q --depth 1 "https://github.com/$1" "$2"\ngit checkout -q FETCH_HEAD\ntest "$(git rev-parse HEAD)" = "$2"\n' \
      > /usr/local/bin/fetch && chmod +x /usr/local/bin/fetch

# openEMS 0.37.0, with the commits that release's submodules name
FROM compiler AS openems
RUN apt-get install -y --no-install-recommends libboost-all-dev libhdf5-dev libvtk9-dev libtinyxml-dev \
      libcgal-dev libfftw3-dev libzmq3-dev python3-dev python3-venv cython3
RUN fetch thliebig/fparser 4b9c845b449b520c4b8c5f23c74cd04820084f81 /src/fparser \
 && fetch thliebig/CSXCAD c46e3206f20027b0b4605c797d07bddab76de942 /src/CSXCAD \
 && fetch thliebig/openEMS 305df56aa7df4d2f18c687083f484a96f9a22610 /src/openEMS
RUN set -e; for name in fparser CSXCAD openEMS; do \
      cmake -S /src/$name -B /build/$name -GNinja -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_INSTALL_PREFIX=/opt/openems -DFPARSER_ROOT_DIR=/opt/openems -DCSXCAD_ROOT_DIR=/opt/openems; \
      cmake --build /build/$name --parallel $JOBS --target install; done
COPY audit/requirements.txt /tmp/
RUN python3 -m venv /opt/venv --system-site-packages \
 && /opt/venv/bin/pip install --no-cache-dir --no-deps -r /tmp/requirements.txt
# triangle has no ARM64 package. Its C code is a submodule of the release.
RUN fetch drufat/triangle 595b43eb6682992a0b1012b9671bf860c0e6ae56 /src/triangle \
 && git -C /src/triangle submodule update -q --init --depth 1 \
 && /opt/venv/bin/pip install --no-cache-dir --no-deps --no-build-isolation /src/triangle
ENV CSXCAD_INSTALL_PATH=/opt/openems OPENEMS_INSTALL_PATH=/opt/openems
RUN export CXXFLAGS=-I/opt/openems/include LDFLAGS="-L/opt/openems/lib -Wl,-rpath,/opt/openems/lib" SETUPTOOLS_SCM_PRETEND_VERSION=0.37.0; \
    /opt/venv/bin/pip install --no-cache-dir --no-deps --no-build-isolation /src/CSXCAD/python \
 && /opt/venv/bin/pip install --no-cache-dir --no-deps --no-build-isolation /src/openEMS/python
RUN fetch antmicro/gerber2ems 487f5478ff29cb54a08aacdbd948753000ba0773 /src/gerber2ems \
 && SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 /opt/venv/bin/pip install --no-cache-dir --no-deps --no-build-isolation /src/gerber2ems

FROM compiler AS fields
RUN apt-get install -y --no-install-recommends libomp-dev wx3.2-headers libwxgtk3.2-dev
RUN fetch iic-jku/FasterCap 171f2462fc33b1e67e8d02227c7d141fe95ee3ee /src/FasterCap \
 && fetch iic-jku/LinAlgebra 4da8bf29cb004239ba8152bd6afd4b1f7e8a2821 /src/LinAlgebra \
 && fetch iic-jku/Geometry 426c1970ab71a4a1cf75bc15ff55d28b6281dde6 /src/Geometry \
 && cmake -S /src/FasterCap -B /build/FasterCap -DCMAKE_BUILD_TYPE=Release -DFASTFIELDSOLVERS_HEADLESS=ON \
 && cmake --build /build/FasterCap --parallel $JOBS \
 && install -D "$(find /build/FasterCap -name FasterCap -type f -perm -u+x | head -1)" /opt/fields/bin/FasterCap
# FastHenry is C from 1996. Newer compilers reject its implicit declarations by default.
RUN fetch ediloren/FastHenry2 363e43ed57ad3b9affa11cba5a86624fad0edaa9 /src/FastHenry2 \
 && mkdir -p /src/FastHenry2/bin \
 && make -C /src/FastHenry2/src/fasthenry fasthenry \
      CC="gcc -std=gnu89 -fcommon -w -fpermissive" CFLAGS="-O2 -DFOUR -m64" CFLAGS="-O2 -DFOUR" \
 && install -D "$(find /src/FastHenry2 -name fasthenry -type f -perm -u+x | head -1)" /opt/fields/bin/fasthenry

FROM compiler AS elmer
RUN fetch ElmerCSC/elmerfem ab1ecf1b846f5f4e577434e6195153e3581304ed /src/elmer \
 && cmake -S /src/elmer -B /build/elmer -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/opt/elmer \
      -DWITH_MPI=OFF -DWITH_ELMERGUI=OFF -DWITH_OpenMP=ON \
 && cmake --build /build/elmer --parallel $JOBS --target install

FROM compiler AS palace
RUN apt-get install -y --no-install-recommends libopenmpi-dev openmpi-bin python3 zlib1g-dev
RUN fetch awslabs/palace 517fb78665f824d9603a1efd0a5f2f494685f924 /src/palace \
 && cmake -S /src/palace -B /build/palace -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/opt/palace \
      -DPALACE_WITH_SLEPC=OFF -DPALACE_WITH_ARPACK=ON -DPALACE_WITH_MAGMA=OFF \
      -DPALACE_WITH_SUNDIALS=OFF -DPALACE_WITH_GSLIB=OFF -DPALACE_WITH_LIBXSMM=OFF \
 && cmake --build /build/palace --parallel $JOBS

FROM base AS audit
RUN apt-get install -y --no-install-recommends python3-numpy python3-scipy \
      kicad=9.0.8+dfsg-1~bpo13+1 ngspice=44.2+ds-1 gerbv gmsh gnuradio octave \
      libboost-program-options1.83.0 libboost-thread1.83.0 libhdf5-cpp-310 libvtk9.3 libtinyxml2.6.2v5 \
      libfftw3-single3 libfftw3-double3 libopenblas0 libomp5 libwxbase3.2-1t64 libgfortran5 make
COPY --from=openems /opt/openems /opt/openems
COPY --from=openems /opt/venv /opt/venv
COPY --from=fields /opt/fields /opt/fields
COPY --from=elmer /opt/elmer /opt/elmer
ENV PATH=/opt/venv/bin:/opt/openems/bin:/opt/fields/bin:/opt/elmer/bin:/usr/bin:/bin \
    OPENEMS_INSTALL_PATH=/opt/openems CSXCAD_INSTALL_PATH=/opt/openems ELMER_HOME=/opt/elmer \
    KICAD9_SYMBOL_DIR=/usr/share/kicad/symbols KICAD9_FOOTPRINT_DIR=/usr/share/kicad/footprints \
    HOME=/tmp MPLCONFIGDIR=/tmp/mpl PYTHONDONTWRITEBYTECODE=1 QT_QPA_PLATFORM=offscreen
RUN apt-get install -y --no-install-recommends python3-gmsh
WORKDIR /work

# Palace takes an hour to build, so only tier 3 uses this image.
FROM audit AS audit-palace
RUN apt-get install -y --no-install-recommends openmpi-bin
COPY --from=palace /opt/palace /opt/palace
ENV PATH=/opt/palace/bin:$PATH OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1
