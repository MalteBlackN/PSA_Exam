TOML_FULL_GRAMMAR = {
    "<start>": ["<toml>"],
    "<toml>": ["<expression><toml_tail>"],
    "<toml_tail>": ["", "<newline><expression><toml_tail>"],
    "<expression>": [
        "<ws><opt_comment>",
        "<ws><keyval><ws><opt_comment>",
        "<ws><table><ws><opt_comment>",
    ],
    "<opt_comment>": ["", "<comment>"],
    # Whitespace and newlines
    "<ws>": ["", "<wschar>", "<wschar><ws>"],
    "<wschar>": [" ", "\t"],
    "<newline>": ["\n", "\r\n"],
    # Comments
    "<comment>": ["#<comment_body>"],
    "<comment_body>": [
        "",
        " comment",
        " # nested hash",
        " unicode: æøå / 日本語",
    ],
    # Keys and key-value pairs
    "<keyval>": ["<key><keyval_sep><val>"],
    "<key>": ["<simple_key>", "<dotted_key>"],
    "<simple_key>": ["<unquoted_key>", "<quoted_key>"],
    "<unquoted_key>": [
        "<key_char>",
        "<key_char><unquoted_key_tail>",
    ],
    "<unquoted_key_tail>": [
        "<key_char>",
        "<key_char><unquoted_key_tail>",
    ],
    "<key_char>": ["a", "z", "A", "Z", "0", "9", "_", "-", "key_1", "item-2"],
    "<quoted_key>": ["<basic_string>", "<literal_string>"],
    "<dotted_key>": ["<simple_key><dot_sep><simple_key><dotted_key_tail>"],
    "<dotted_key_tail>": ["", "<dot_sep><simple_key><dotted_key_tail>"],
    "<dot_sep>": ["<ws>.<ws>"],
    "<keyval_sep>": ["<ws>=<ws>"],
    # Values
    "<val>": [
        "<string>",
        "<boolean>",
        "<array>",
        "<inline_table>",
        "<date_time>",
        "<float>",
        "<integer>",
    ],
    # Strings (basic, multiline basic, literal, multiline literal)
    "<string>": [
        "<basic_string>",
        "<ml_basic_string>",
        "<literal_string>",
        "<ml_literal_string>",
    ],
    "<basic_string>": ['"<basic_body>"'],
    "<basic_body>": [
        "",
        "<basic_piece>",
        "<basic_piece><basic_body>",
    ],
    "<basic_piece>": [
        "hello",
        " ",
        "\t",
        "!",
        "~",
        "æøå",
        "<escaped>",
    ],
    "<escaped>": [
        '\\"',
        "\\\\",
        "\\b",
        "\\e",
        "\\f",
        "\\n",
        "\\r",
        "\\t",
        "\\x41",
        "\\u00E5",
        "\\U00000041",
    ],
    "<ml_basic_string>": ['"""<ml_basic_body>"""'],
    "<ml_basic_body>": [
        "",
        "<mlb_item>",
        "<mlb_item><ml_basic_body>",
    ],
    "<mlb_item>": [
        "<basic_piece>",
        "<newline>",
        "\\\n",
        "\\ \n  ",
    ],
    "<literal_string>": ["'<literal_body>'"],
    "<literal_body>": [
        "",
        "<literal_piece>",
        "<literal_piece><literal_body>",
    ],
    "<literal_piece>": [
        "plain text",
        " ",
        "\t",
        "C:\\path\\to\\file",
        'quotes "inside" literal',
        "æøå",
    ],
    "<ml_literal_string>": ["'''<ml_literal_body>'''"],
    "<ml_literal_body>": [
        "",
        "<mll_item>",
        "<mll_item><ml_literal_body>",
    ],
    "<mll_item>": [
        "<literal_piece>",
        "<newline>",
    ],
    # Integers (decimal, hex, octal, binary with optional signs and underscores)
    "<integer>": [
        "<dec_int>",
        "<hex_int>",
        "<oct_int>",
        "<bin_int>",
    ],
    "<sign>": ["", "+", "-"],
    "<dec_int>": [
        "<sign>0",
        "<sign>1",
        "<sign>42",
        "<sign>1_000",
        "<sign>9_876_543",
    ],
    "<hex_int>": [
        "0x0",
        "0xFF",
        "0xdead_beef",
        "0x1_2_A_f",
    ],
    "<oct_int>": [
        "0o0",
        "0o755",
        "0o1_2_7",
    ],
    "<bin_int>": [
        "0b0",
        "0b1010",
        "0b1100_0101",
    ],
    # Floats (decimal/exponent/special)
    "<float>": [
        "<dec_int>.<frac_digits>",
        "<dec_int><exp>",
        "<dec_int>.<frac_digits><exp>",
        "<special_float>",
    ],
    "<frac_digits>": ["0", "5", "14", "1_000.5_0", "25"],
    "<exp>": ["e0", "e+10", "e-5", "E+22", "E-01", "e1_0"],
    "<special_float>": ["inf", "+inf", "-inf", "nan", "+nan", "-nan"],
    # Booleans
    "<boolean>": ["true", "false"],
    # Date and Time (RFC 3339 forms)
    "<date_time>": [
        "<offset_date_time>",
        "<local_date_time>",
        "<local_date>",
        "<local_time>",
    ],
    "<offset_date_time>": [
        "<full_date>T<full_time>",
        "<full_date> <full_time>",
    ],
    "<local_date_time>": [
        "<full_date>T<partial_time>",
        "<full_date> <partial_time>",
    ],
    "<local_date>": ["<full_date>"],
    "<local_time>": ["<partial_time>"],
    "<full_date>": [
        "1979-05-27",
        "2026-11-27",
        "2000-02-29",
    ],
    "<full_time>": [
        "<partial_time>Z",
        "<partial_time>+01:00",
        "<partial_time>-07:00",
    ],
    "<partial_time>": [
        "07:32:00",
        "23:59:59",
        "00:00:00.500",
        "12:34:56.123456",
        "08:15",
    ],
    # Arrays
    "<array>": [
        "[<ws_comment_newline>]",
        "[<array_values><ws_comment_newline>]",
    ],
    "<array_values>": [
        "<ws_comment_newline><val><ws_comment_newline>",
        "<ws_comment_newline><val><ws_comment_newline>,<array_values>",
        "<ws_comment_newline><val><ws_comment_newline>,",
    ],
    "<ws_comment_newline>": [
        "",
        "<ws><newline><ws_comment_newline>",
        "<ws><comment><newline><ws_comment_newline>",
        "<wschar><ws_comment_newline>",
    ],
    # Tables (standard and array of tables)
    "<table>": ["<std_table>", "<array_table>"],
    "<std_table>": ["[<ws><key><ws>]"],
    "<array_table>": ["[[<ws><key><ws>]]"],
    # Inline tables
    "<inline_table>": [
        "{<ws_comment_newline>}",
        "{<inline_table_keyvals><ws_comment_newline>}",
    ],
    "<inline_table_keyvals>": [
        "<ws_comment_newline><keyval><ws_comment_newline>",
        "<ws_comment_newline><keyval><ws_comment_newline>,<inline_table_keyvals>",
        "<ws_comment_newline><keyval><ws_comment_newline>,",
    ],
}