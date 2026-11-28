#!/bin/bash
export JAVA_HOME=~/workspace/tools/jdk-17.0.12+7
export PATH=$JAVA_HOME/bin:$PATH
cd ~/workspace/global-entity-parser-work
~/workspace/tools/scala-2.13.15/bin/scalac -d target/classes $(find src/main/scala -name "*.scala") 2>&1 | grep -v "^warning"
if [ $? -eq 0 ]; then
    ~/workspace/tools/scala-2.13.15/bin/scala -cp target/classes:src/main/resources com.entityparser.eval.CountryDetectionEvaluation 2>&1
else
    echo "Compilation failed"
    exit 1
fi