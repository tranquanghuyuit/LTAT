package com.example.demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileServer {
    private final Path baseDir;

    public FileServer(Path baseDir) {
        this.baseDir = baseDir.normalize().toAbsolutePath();
    }

    public String readFile(String userPath) throws IOException {
        if (userPath == null || userPath.isEmpty()) {
            throw new IllegalArgumentException("empty path");
        }

        Path requested = baseDir.resolve(userPath).normalize().toAbsolutePath();
        if (!requested.startsWith(baseDir)) {
            throw new SecurityException("path escapes base directory");
        }
        return Files.readString(requested, StandardCharsets.UTF_8);
    }
}
