# MolScout Stage 5–7 standalone test package (fixed)

This archive includes both the Stage 5 source-scaffold enumeration module and the Stage 6–7 review bridge module. The former is imported by tests of the latter, so **keep all four Python files together** when testing.

To run the tests in Google Colab:

```python
from google.colab import files
import zipfile, pathlib, subprocess, sys
files.upload()
p=pathlib.Path("/content/molscout_stage5_to7_fixed")
p.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile("MolScout_Stage5_to7_SelfContained_Tests_Fixed.zip") as z:z.extractall(p)
result=subprocess.run([sys.executable,"-m","unittest","discover","-v","-p","test_*.py"],cwd=p,text=True,capture_output=True)
print(result.stdout);print(result.stderr)
assert result.returncode==0,"Tests failed; read output above"
```

Do not confuse these isolated unit tests with end-to-end PDF extraction accuracy. The scaffold is manually transcribed from PDF and source review remains outstanding. The stage6/7 bridge writes review-only results, not approved molecules.
