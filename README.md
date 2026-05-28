# Proposition Extraction and SAT/UNSAT Pipeline

This folder contains the scripts and JSON files used to run the thesis experiment pipeline.

The experiment has two main parts:

1. **Baseline**  
   Extracts propositions using regex-based baseline.

2. **LLM pipeline**  
   Uses propositions extracted by the LLM, validates them with Pydantic, combines them with rules, constructs Boolean formulas using SymPy, and checks whether the formula is SAT or UNSAT.
## 1. Required Python packages

Install the required packages before running the scripts:

```bash
pip install pydantic sympy
```

The scripts use:

- `pydantic` for validating proposition structure.
- `sympy` for constructing Boolean formulas and checking satisfiability.

---
## 2. Input file formats

### 2.1 Examples file

The examples file contains the original text examples.

Example format:

```json
[
  {
    "id": 1,
    "text": "The cat is blue."
  }
]
```

### 2.2 Ground truth propositions file

The ground truth file contains the manually defined propositions for each example.

Example format:

```json
[
  {
    "id": 1,
    "ground_truth_propositions": [
      {
        "subject": "cat",
        "predicate": "be",
        "object": "blue",
        "polarity": true
      }
    ]
  }
]
```

### 2.3 LLM propositions file

The LLM propositions file contains propositions extracted by the LLM.

Example format:

```json
[
  {
    "id": 1,
    "llm_propositions": [
      {
        "subject": "cat",
        "predicate": "be",
        "object": "blue",
        "polarity": true
      }
    ]
  }
]
```

### 2.4 Rules file

The rules file contains the logical rules for each example.

Example format:

```json
[
  {
    "id": 1,
    "rules": "∀x: be(x,blue) → be(x,young)"
  }
]
```

The rule ID must match the example ID.

---

## 3. Proposition schema

Every proposition must follow this structure:

```json
{
  "subject": "cat",
  "predicate": "be",
  "object": "blue",
  "polarity": true
}
```
## 4. Baseline pipeline

### 4.1 Purpose

The baseline pipeline extracts propositions from the original text using regex patterns.

It is used as a non-LLM comparison method.

### 4.2 Script

Use:

```text
baseline_extractor.py
```

### 4.3 Run command

```bash
python baseline_extractor.py --input examples.json --output baseline_output.json
```

### 4.4 Output

The output file contains the extracted baseline propositions.

Example output:

```json
{
  "id": 1,
  "text": "The cat is blue.",
  "baseline_propositions": [
    {
      "subject": "cat",
      "predicate": "be",
      "object": "blue",
      "polarity": true
    }
  ],
  "valid": true,
  "status": "ok"
}
```
## 5. Ground truth SAT/UNSAT pipeline

### 5.1 Purpose

This pipeline uses the ground truth propositions and the rules to construct Boolean formulas and check SAT/UNSAT.

### 5.2 Script

Use:

```text
sat_formula_pipeline.py
```

### 5.3 Run command

```bash
python sat_formula_pipeline.py --examples ground_truth_propositions.json --rules rules.json --output sat_results.json
```

### 5.4 What the script does

For each example, it:

1. Reads the ground truth propositions.
2. Converts propositions into Boolean atoms.
3. Reads the rules for the same example ID.
4. Instantiates universal rules using the entities in the example.
5. Constructs a full Boolean formula.
6. Uses SymPy to check satisfiability.
7. Saves the formula and SAT/UNSAT result.

### 5.5 Example

Input proposition:

```json
{
  "subject": "cat",
  "predicate": "be",
  "object": "blue",
  "polarity": true
}
```

Rule:

```text
∀x: be(x,blue) → be(x,young)
```

Constructed formula:

```text
be(cat,blue) ∧ (be(cat,blue) → be(cat,young))
```

SAT result:

```text
SAT
```

---

## 6. LLM SAT/UNSAT pipeline

### 6.1 Purpose

This pipeline uses propositions extracted by the LLM instead of the ground truth propositions.

It validates the LLM propositions with Pydantic before formula construction.

### 6.2 Script

Use:

```text
llm_sat_formula_pipeline.py
```

### 6.3 Run command

```bash
python llm_sat_formula_pipeline.py --llm "llm_propositions.json" --rules "rules.json" --output llm_sat_results.json
```

### 6.4 What the script does

For each example, it:

1. Reads the LLM propositions.
2. Validates the propositions using Pydantic.
3. Converts valid propositions into Boolean atoms.
4. Reads the rules with the same example ID.
5. Instantiates universal rules.
6. Constructs the Boolean formula.
7. Uses SymPy to check SAT/UNSAT.
8. Saves the formula, SAT/UNSAT result, and parse errors if any.

### 6.5 Output format

Example output:

```json
{
  "id": 1,
  "llm_propositions_valid": true,
  "llm_propositions": [
    {
      "subject": "cat",
      "predicate": "be",
      "object": "blue",
      "polarity": true
    }
  ],
  "rules_raw": "∀x: be(x,blue) → be(x,young)",
  "domain_used_for_instantiation": ["cat"],
  "formula": "be(cat,blue) ∧ (be(cat,blue) → be(cat,young))",
  "sat_result": "SAT",
  "parse_errors": []
}
```

## 7. Recommended running order

Run the files in this order:

### Step 1: Run baseline extraction

```bash
python baseline_extractor.py --input examples.json --output baseline_output.json
```

### Step 2: Run ground truth SAT/UNSAT check

```bash
python sat_formula_pipeline.py --examples ground_truth_propositions.json --rules rules.json --output sat_results.json
```

### Step 3: Run LLM SAT/UNSAT check

```bash
python llm_sat_formula_pipeline.py --llm "llm_propositions.json" --rules "rules.json" --output llm_sat_results.json
```

### Step 4: Compare outputs manually 
Compare:

```text
ground truth propositions
baseline propositions
LLM propositions
ground truth SAT/UNSAT
LLM SAT/UNSAT
```

---

## 8. Notes and limitations

- The baseline is deterministic and regex-based, so it only extracts patterns it was designed to recognize.
- The LLM propositions are validated structurally with Pydantic, but validation does not mean the propositions are semantically correct.
- SAT/UNSAT depends on both the extracted propositions and the rules.
- If the LLM extracts the wrong predicate, entity, object, or polarity, the final formula and SAT/UNSAT result may also become wrong.
- The script records parse errors in the output JSON when a rule or formula part cannot be processed.

---

