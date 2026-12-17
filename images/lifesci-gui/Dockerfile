FROM localhost:5000/lifesci-gui:1.4 AS qpbuilder

USER root
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends openjdk-21-jdk-headless curl unzip python3 \
 && rm -rf /var/lib/apt/lists/*

COPY patch_qupath_build.py /tmp/patch_qupath_build.py
COPY qupath-src-060.tar.gz /tmp/qupath-src-060.tar.gz
RUN mkdir -p /src \
 && tar -xzf /tmp/qupath-src-060.tar.gz --strip-components=1 -C /src \
 && python3 /tmp/patch_qupath_build.py /src \
 && curl -sSL --retry 5 -o /tmp/gradle.zip https://mirrors.cloud.tencent.com/gradle/gradle-8.14-bin.zip \
 && unzip -q /tmp/gradle.zip -d /opt \
 && cd /src \
 && JAVA_HOME=/usr/lib/jvm/java-21-openjdk-arm64 /opt/gradle-8.14/bin/gradle --no-daemon \
      -P toolchain=21 -x test -x assembleJavadocs -x generateLicenseReport installDist \
 && ls -la /src/build/install/QuPath/bin/QuPath

FROM localhost:5000/lifesci-gui:1.4

USER root
ENV DEBIAN_FRONTEND=noninteractive
# python3-uno for UNO-driven LibreOffice artifact generation and GTK/JavaFX runtime libs.
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3-uno libgtk-3-0 libxtst6 libxxf86vm1 libxrender1 libxi6 \
 && rm -rf /var/lib/apt/lists/*

COPY --from=qpbuilder /src/build/install/QuPath /opt/qupath
RUN ln -sf /opt/qupath/bin/QuPath /usr/local/bin/qupath
