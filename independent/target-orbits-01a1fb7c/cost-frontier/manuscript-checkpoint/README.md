# Recovering a manuscript checkpoint

Evidence baseline: 45a68338b703f27086e453360787c6226460765c. Each commit on this branch records a complete, encrypted LaTeX source archive. The owner holds the passphrase file separately. Obtain the checkpoint and checksum from the same Git revision. From this directory run:

```
openssl enc -d -aes-256-cbc -pbkdf2 -iter 300000 -md sha256 -in source.zip.enc -out recovered.zip -pass file:/path/to/recovery.key
```

Compare the recovered ZIP's SHA-256 to the value in source.sha256 before extracting it. Compile main.tex twice with pdfLaTeX in the extraction directory. All required artwork is included. The Git history retains each previous version.
