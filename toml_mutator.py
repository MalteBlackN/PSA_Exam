"""
TOML-specific mutator for greybox fuzzing.
Extends the basic Mutator with structure-preserving TOML mutations.
"""

import random
from fuzzingbook.fuzzingbook.GreyboxFuzzer import Mutator


class TomlMutator(Mutator):
    """TOML-aware mutator with structure-preserving mutations."""

    # Expanded mutations that stay within TOML spec
    TOML_VALUE_MUTATIONS = [
        # Booleans
        "true", "false",
        
        # Integers (various formats)
        "0", "1", "-1", "42", "1_000", "1_000_000",
        "0x0", "0xFF", "0xDEAD_BEEF",
        "0o0", "0o755", "0o777",
        "0b0", "0b1", "0b1010_1010",
        
        # Floats (various formats)
        "0.0", "1.0", "-0.01", "3.14", "2.71",
        "1e0", "1e10", "1e-10", "5e+22",
        "0.0e0", "1_000.5_0",
        "nan", "inf", "-inf", "+inf",
        
        # Strings (various formats)
        '""', '"hello"', '"world"', '"test"',
        '"\n"', '"\t"', '"\\"', '"\\u0041"',
        "''", "'hello'", "'world'", "'test'",
        '"""empty"""', '"""multiline\nstring"""',
        "'''empty'''", "'''multiline\nstring'''",
        
        # Collections
        "[]", "[1, 2, 3]", "[true, false]",
        '["a", "b"]',
        "{}", "{ }", "{ key = 1 }",
        
        # Dates/Times (RFC 3339)
        "1979-05-27",
        "1979-05-27T07:32:00Z",
        "1979-05-27T07:32:00-07:00",
        "1979-05-27T07:32:00.999",
        "07:32:00",
        "07:32:00.5",
    ]

    def __init__(self):
        super().__init__()
        # Add TOML-specific mutators
        self.mutators.append(self.mutate_toml_value)
        self.mutators.append(self.mutate_boolean)
        self.mutators.append(self.mutate_number_format)
        self.mutators.append(self.mutate_string_escapes)
        self.mutators.append(self.swap_string_formats)

    def mutate_toml_value(self, inp: str) -> str:
        """Replace assignment value with another valid TOML value."""
        lines = inp.splitlines(keepends=True)
        candidates = [
            index
            for index, line in enumerate(lines)
            if "=" in line 
            and line.lstrip() 
            and not line.lstrip().startswith("#") 
            and '"""' not in line 
            and "'''" not in line 
        ]
        if not candidates: 
            return self.insert_random_character(inp)

        line_index = random.choice(candidates)
        line = lines[line_index] 
        prefix, line_ending = line.rstrip("\r\n"), line[len(line.rstrip("\r\n")) :] 
        key, _ = prefix.split("=", 1) 
        lines[line_index] = f"{key}= {random.choice(self.TOML_VALUE_MUTATIONS)}{line_ending}"
        return "".join(lines)

    def mutate_boolean(self, inp: str) -> str:
        """Flip boolean values (true <-> false)."""
        if "true" in inp or "false" in inp:
            if random.choice([True, False]) and "true" in inp:
                return inp.replace("true", "false", 1)
            elif "false" in inp:
                return inp.replace("false", "true", 1)
        return self.insert_random_character(inp)

    def mutate_number_format(self, inp: str) -> str:
        """Change number formats while keeping same value (e.g., 42 -> 0x2A -> 0o52)."""
        lines = inp.splitlines(keepends=True) 
        
        # Find lines with simple integer assignments
        for i, line in enumerate(lines):
            if "=" in line and not line.lstrip().startswith("#"):
                try:
                    key, val = line.split("=", 1)
                    val_part = val.strip().split()[0]  # Get first token (before comment/newline)
                    
                    # Try to parse as decimal integer
                    if val_part.isdigit() or (val_part.startswith("-") and val_part[1:].isdigit()):
                        num = int(val_part)
                        
                        # Generate alternative formats
                        formats = [
                            str(num),  # decimal
                            f"0x{abs(num):X}" if num >= 0 else f"-0x{abs(num):X}",  # hex
                            f"0o{abs(num):o}" if num >= 0 else f"-0o{abs(num):o}",  # octal
                            f"0b{abs(num):b}" if num >= 0 else f"-0b{abs(num):b}",  # binary
                        ]
                        new_num_format = random.choice(formats)
                        lines[i] = line.replace(val_part, new_num_format, 1)
                        return "".join(lines)
                except (ValueError, IndexError):
                    pass
        
        return self.insert_random_character(inp)

    def mutate_string_escapes(self, inp: str) -> str:
        """Add or modify escape sequences in strings."""
        if '"' in inp or "'" in inp:
            escapes = ["\\n", "\\t", "\\r", "\\\\", '\\"']
            # Find a simple string and try to add an escape
            lines = inp.splitlines(keepends=True)
            for i, line in enumerate(lines):
                if '"' in line and "=" in line:
                    # Insert escape sequence
                    idx = line.rfind('"')
                    if idx > 0:
                        lines[i] = line[:idx] + random.choice(escapes) + line[idx:]
                        return "".join(lines)
        
        return self.insert_random_character(inp)

    def swap_string_formats(self, inp: str) -> str:
        """Change between string formats: "basic" <-> 'literal' <-> \"\"\"multiline\"\"\"."""
        if '"' in inp or "'" in inp:
            if '"""' in inp and random.choice([True, False]):
                # Try to convert triple to single
                return inp.replace('"""', '"', 2)
            elif "'''" in inp and random.choice([True, False]):
                return inp.replace("'''", "'", 2)
            elif '"' in inp and random.choice([True, False]):
                # Random string format swap
                lines = inp.splitlines(keepends=True)
                for i, line in enumerate(lines):
                    if '="' in line and not '"""' in line:
                        # Simple heuristic: convert basic to literal
                        try:
                            key, val = line.split("=", 1)
                            if val.strip().startswith('"') and not '\\' in val:
                                # Safe to convert
                                new_val = val.replace('"', "'")
                                lines[i] = key + "=" + new_val
                                return "".join(lines)
                        except:
                            pass
        
        return self.insert_random_character(inp)
