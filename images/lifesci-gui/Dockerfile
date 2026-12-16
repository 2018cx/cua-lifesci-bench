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
      python3-pip openbabel python3-openbabel autodock-vina \
 && rm -rf /var/lib/apt/lists/*

COPY patch_pymol.py /tmp/patch_pymol.py
RUN python3 /tmp/patch_pymol.py && ln -sf /usr/bin/imagej /usr/local/bin/imagej || true

# Pinned scientific Python stack for repo-grounded tasks (wfdb-python, biopython, ML/DL).
RUN python3 -m pip install --no-cache-dir --break-system-packages --ignore-installed \
      -i https://pypi.tuna.tsinghua.edu.cn/simple \
      numpy==2.2.6 pandas==2.2.3 scipy==1.15.3 scikit-learn==1.6.1 \
      matplotlib==3.10.3 pillow==11.2.1 wfdb==6.3.0 biopython==1.88 \
      scikit-image==0.26.0 lifelines==0.30.3 rdkit==2026.9.3 plip==3.0.1 \
 && python3 -c "import numpy, pandas, scipy, sklearn, matplotlib, PIL, wfdb, Bio, skimage, lifelines, rdkit, plip; print('sci-stack-ok', wfdb.__version__, Bio.__version__, skimage.__version__, lifelines.__version__, rdkit.__version__)"
