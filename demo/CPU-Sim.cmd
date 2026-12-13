@echo off
setlocal
pushd "%~dp0"
if not defined CPUSIM_JAR set "CPUSIM_JAR=%~dp0..\.demo-runtime\cpu\CPUSim-4.0.11.jar"
if not defined JAVA8_EXE set "JAVA8_EXE=%~dp0..\.demo-runtime\java\bin\java.exe"
if not exist "%CPUSIM_JAR%" goto missing
if not exist "%JAVA8_EXE%" goto missing
if /i "%~1"=="gui" (
 "%JAVA8_EXE%" -jar "%CPUSIM_JAR%" -m RV16.cpu -t common.a
) else (
 echo Running the shared loop. Expect 24.
 "%JAVA8_EXE%" -jar "%CPUSIM_JAR%" -m RV16.cpu -t common.a -c
)
goto done
:missing
echo Set CPUSIM_JAR to the extracted CPU Sim 4 jar and JAVA8_EXE to Java 8 with JavaFX.
:done
popd
if "%~1"=="" pause
