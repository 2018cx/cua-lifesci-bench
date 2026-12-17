"""Patch a QuPath v0.6.0 source checkout to use fast mirrors and skip javadocs.

Usage: python3 patch_qupath_build.py /path/to/qupath
"""
from pathlib import Path
import sys

root = Path(sys.argv[1])

def replace_required(path, old, new):
    p = root / path
    s = p.read_text()
    if new in s:
        return
    assert old in s, f'pattern not found in {path}'
    p.write_text(s.replace(old, new))

replace_required(
    'settings.gradle.kts',
    'pluginManagement {\n    plugins {\n        kotlin("jvm") version "2.0.21"\n    }\n}',
    'pluginManagement {\n    repositories {\n        maven { url = uri("https://maven.aliyun.com/repository/gradle-plugin") }\n'
    '        maven { url = uri("https://maven.aliyun.com/repository/public") }\n        gradlePluginPortal()\n    }\n'
    '    plugins {\n        kotlin("jvm") version "2.0.21"\n    }\n}')

replace_required(
    'settings.gradle.kts',
    '    repositories {\n        maven("https://maven.scijava.org/content/groups/public/")\n    }',
    '    repositories {\n        maven("https://maven.aliyun.com/repository/public")\n'
    '        maven("https://maven.scijava.org/content/groups/public/")\n        mavenCentral()\n    }')

replace_required(
    'buildSrc/settings.gradle.kts',
    'pluginManagement {\n    plugins {',
    'pluginManagement {\n    repositories {\n'
    '        maven { url = uri("https://maven.aliyun.com/repository/gradle-plugin") }\n'
    '        maven { url = uri("https://maven.aliyun.com/repository/public") }\n'
    '        gradlePluginPortal()\n    }\n    plugins {')

replace_required(
    'buildSrc/build.gradle.kts',
    'repositories {\n    mavenCentral()\n    gradlePluginPortal()\n}',
    'repositories {\n    maven { url = uri("https://maven.aliyun.com/repository/public") }\n'
    '    mavenCentral()\n    gradlePluginPortal()\n}')

replace_required(
    'buildSrc/src/main/kotlin/qupath.common-conventions.gradle.kts',
    'repositories {\n\n    val useLocal',
    'repositories {\n\n    maven {\n        name = "AliyunMirror"\n'
    '        url = uri("https://maven.aliyun.com/repository/public")\n    }\n\n    val useLocal')
print('QuPath build scripts patched')
