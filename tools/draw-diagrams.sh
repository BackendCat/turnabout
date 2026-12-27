#!/bin/bash
# Renders DIAGRAMS/*.puml to light and dark SVGs in DIAGRAMS/img. Files that start with `_` are includes.
# Usage: PLANTUML_JAR=path/to/plantuml.jar FONTS=path/to/ttf/folder tools/draw-diagrams.sh
# It needs Java. The pictures here are from PlantUML 1.2026.10 and the DejaVu Sans fonts 2.37, whose sizes the layout uses.
set -euo pipefail

unset CDPATH
cd "$(dirname "$0")/../docs/architecture/diagrams"
: "${PLANTUML_JAR:?name the PlantUML jar in PLANTUML_JAR}" "${FONTS:?name the folder of DejaVuSans.ttf in FONTS}"
# Java reads options from these, and one that scales the screen would scale the text.
unset _JAVA_OPTIONS JAVA_TOOL_OPTIONS JDK_JAVA_OPTIONS
views=([!_]*.puml)

render() { # render THEME FLAG..
  java -Djava.awt.headless=true -Dsun.java2d.fontpath="$FONTS" -jar "$PLANTUML_JAR" -tsvg -nometadata -failfast2 \
    -o "img/$1" "${@:2}" "${views[@]}"
}
render light
render dark -darkmode -DTHEME=dark
sed -i "s/font-family=\"'DejaVu Sans'\"/font-family=\"'DejaVu Sans', Verdana, sans-serif\"/g" img/{light,dark}/*.svg
