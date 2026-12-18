Memtest with 100 iterations with a 1024-byte buffer
uSBS setting    enable_asan = False

Use memtest.elf-r, memtest.bin and map.json from the same rewrite of
../original/memtest.elf. The launchers call prepare.py to validate the
files and regenerate benchmark.yml and build.json. The file
instrumentation.json records the build settings and source hashes.
