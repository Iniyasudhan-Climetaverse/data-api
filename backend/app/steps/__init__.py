"""
One file per step. Every step file has the same layout:

    # ======== PASTE REAL CLASS BELOW THIS LINE ========
    class Dummy...:        placeholder logic (returns realistic sample output)
    # ======== PASTE REAL CLASS ABOVE THIS LINE ========

    def run(job: JobContext, ...) -> <StepResult>:
        the ONLY function the routes call

To plug in real logic:
  1. Paste the real class between the two PASTE lines (you can delete the Dummy class).
  2. Change ONLY the inside of run() so it calls the new class.
  3. run() must keep its name, its inputs and its Result model, and set placeholder=False.

    upload.py        step 1  Upload files
    mapping.py       step 2  Check questions (mapping)
    json_builder.py  step 3  Create JSON
    validation.py    step 4  Data validation  -> validation.R
    ambiguity.py     step 5  Ambiguity list   -> ambiguities.xlsx
    cleaning.py      step 6  Data cleaning    -> cleaning.R, cleaning report .xlsx, cleaned .sav
"""
