import os
import sys
import tempfile
from unittest import TestCase

import pytest

from pugsql import compiler, exceptions, statement


class BasicCompilerTest(TestCase):
    def test_setsattr(self):
        m = compiler.Module("tests/sql")
        self.assertEqual(m.username_for_id.name, "username_for_id")

    def test_sets_sqlpaths(self):
        m = compiler.Module("tests/sql")
        self.assertEqual(
            {
                "tests/sql",
            },
            m.sqlpaths,
        )

    def test_function_redefinition(self):
        msg = (
            "Error loading tests/sql/duplicate-name/foo2.sql - a SQL function "
            "named foo was already defined in "
            "tests/sql/duplicate-name/foo.sql."
        )
        with pytest.raises(ValueError, match=msg):
            compiler.Module("tests/sql/duplicate-name")

    def test_reserved_function_name(self):
        msg = (
            "Error loading tests/sql/reserved/disconnect.sql - the function "
            'name "disconnect" is reserved. Please choose another name.'
        )
        with pytest.raises(ValueError, match=msg):
            compiler.Module("tests/sql/reserved")

    @pytest.mark.skipif(
        sys.version_info[:2] < (3, 10), reason="requires Python 3.10"
    )
    def test_filename_in_sql_header_comment(self):
        m = compiler.Module("tests/sql")
        self.assertEqual(
            m.username_for_id.sql,
            "-- pugsql function username_for_id in file "
            "\"tests/sql/basic.sql\" at line 1\n"
            "select username from users where user_id = :user_id"
        )
        self.assertEqual(
            m.multiline_syntax.sql,
            "-- pugsql function multiline_syntax in file "
            "\"tests/sql/multi-statement.sql\" at line 8\n"
            "select * from foo where bar = :bar;"
        )

    def test_multiple_statements_per_file(self):
        m = compiler.Module("tests/sql")
        self.assertEqual(m.basic_statement.name, "basic_statement")
        self.assertEqual(m.multiline_statement.name, "multiline_statement")
        self.assertEqual(m.extra_comments.name, "extra_comments")
        self.assertEqual(m.interstitial_comments.name, "interstitial_comments")
        self.assertEqual(m.multiline_syntax.name, "multiline_syntax")
        self.assertIsInstance(m.multiline_syntax.result, statement.Many)


class ModuleTest(TestCase):
    def test_dialect_no_connection(self):
        m = compiler.Module("tests/sql")
        with pytest.raises(exceptions.NoConnectionError):
            _ = m._dialect

    def test_dialect_works(self):
        m = compiler.Module("tests/sql")
        m.connect("sqlite:///./tests/data/fixtures.sqlite3")
        self.assertEqual(m._dialect.paramstyle, "qmark")

    def test_add_queries(self):
        m = compiler.Module("tests/sql/mod1")
        m.add_queries("tests/sql/mod2")
        self.assertEqual({"tests/sql/mod1", "tests/sql/mod2"}, m.sqlpaths)
        self.assertIsInstance(m.scalar, statement.Statement)
        self.assertIsInstance(m.insert, statement.Statement)


class LeadingCommentsCompilerTest(TestCase):
    def _load_sql(self, content):
        with tempfile.TemporaryDirectory() as tmpdir:
            sqlfile = os.path.join(tmpdir, "queries.sql")
            with open(sqlfile, "w", encoding="utf-8") as f:
                f.write(content)
            return compiler.Module(tmpdir), sqlfile

    def test_leading_block_and_line_comments_multi_statement(self):
        content = (
            "/*\n"
            "file header block comment\n"
            "*/\n"
            "\n"
            "-- single-line comment before first query\n"
            "\n"
            "-- :name greet :one\n"
            "/*\n"
            "comment inside query\n"
            "*/\n"
            "select 'hello' as greeting;\n"
            "\n"
            "-- :name get_user_42 :one\n"
            "-- comment for second query\n"
            "select 42 as user_id;\n"
            "\n"
            "-- :name get_user_with_id :one\n"
            "select :id as user_id;\n"
        )
        m, sqlfile = self._load_sql(content)
        m.connect("sqlite:///:memory:")

        self.assertEqual({"greeting": "hello"}, m.greet())
        self.assertEqual({"user_id": 42}, m.get_user_42())
        self.assertEqual({"user_id": 7}, m.get_user_with_id(id=7))

        if sys.version_info[:2] >= (3, 10):
            self.assertTrue(
                m.get_user_42.sql.startswith(
                    '-- pugsql function get_user_42 in file "%s" at line 13\n'
                    % sqlfile
                )
            )
            self.assertTrue(
                m.get_user_with_id.sql.startswith(
                    '-- pugsql function get_user_with_id in file "%s" '
                    "at line 17\n" % sqlfile
                )
            )

    def test_leading_line_comment_single_statement(self):
        content = (
            "-- leading comment\n"
            "\n"
            "-- :name foo :scalar\n"
            "select 1;\n"
        )
        m, _ = self._load_sql(content)
        m.connect("sqlite:///:memory:")
        self.assertEqual(1, m.foo())

    def test_leading_blank_lines(self):
        content = "\n\n-- :name foo :scalar\nselect 1;\n"
        m, _ = self._load_sql(content)
        m.connect("sqlite:///:memory:")
        self.assertEqual(1, m.foo())

    def test_commented_out_query_in_block_comment(self):
        content = (
            "/*\n"
            "-- :name disabled_top :one\n"
            "select 0;\n"
            "*/\n"
            "\n"
            "-- :name first :scalar\n"
            "select 1;\n"
            "\n"
            "/*\n"
            "-- :name disabled_mid :one\n"
            "select 2;\n"
            "*/\n"
            "\n"
            "-- :name second :scalar\n"
            "select 3;\n"
        )
        m, _ = self._load_sql(content)
        self.assertEqual("first", m.first.name)
        self.assertEqual("second", m.second.name)
        self.assertFalse(hasattr(m, "disabled_top"))
        self.assertFalse(hasattr(m, "disabled_mid"))

    def test_block_comment_marker_in_string_literal(self):
        content = (
            "-- :name first :scalar\n"
            "select '/*' as marker;\n"
            "\n"
            "-- :name second :scalar\n"
            "select 2;\n"
        )
        m, _ = self._load_sql(content)
        m.connect("sqlite:///:memory:")
        self.assertEqual("/*", m.first())
        self.assertEqual(2, m.second())

    def test_sql_before_first_name_raises(self):
        content = (
            "select 0;\n"
            "\n"
            "-- :name foo :one\n"
            "select 1;\n"
        )
        with pytest.raises(ValueError, match="Statement must have a name."):
            self._load_sql(content)

    def test_unterminated_block_comment_raises(self):
        content = (
            "/*\n"
            "unterminated\n"
            "-- :name foo :one\n"
            "select 1;\n"
        )
        with pytest.raises(ValueError, match="Statement must have a name."):
            self._load_sql(content)

    def test_parser_error_line_number_with_leading_comments(self):
        content = (
            "/*\n"
            "header\n"
            "*/\n"
            "\n"
            "-- :name foo :invalid\n"
            "select 1;\n"
        )
        with pytest.raises(
            exceptions.ParserError,
            match=r":5:14 - unrecognized keyword ':invalid'",
        ):
            self._load_sql(content)
