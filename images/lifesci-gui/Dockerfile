FROM ghcr.io/trycua/linux:24.04

USER root
ENV DEBIAN_FRONTEND=noninteractive
# Use a fast Ubuntu ports mirror for the arm64 build and drop unrelated third-party repos.
RUN rm -f /etc/apt/sources.list.d/docker.list /etc/apt/sources.list.d/mozilla.list /etc/apt/sources.list.d/xtradeb-apps.list \
 && sed -i 's|http://ports.ubuntu.com/ubuntu-ports|https://mirrors.ustc.edu.cn/ubuntu-ports|g' /etc/apt/sources.list.d/ubuntu.sources \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
      pymol imagej igv libreoffice-calc libreoffice-writer ugene gimp \
      file fonts-dejavu-core mesa-utils libgl1-mesa-dri libglx-mesa0 \
 && rm -rf /var/lib/apt/lists/*

COPY patch_pymol.py /tmp/patch_pymol.py
RUN python3 /tmp/patch_pymol.py && ln -sf /usr/bin/imagej /usr/local/bin/imagej || true
