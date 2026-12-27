import sys
from unittest import TestCase

import pytest

from pugsql import parser, statement
from pugsql.exceptions import ParserError


def sql(path):
    return open("tests/sql/%s.sql" % path, "r").read()


def parse(path):
    return parser.parse(sql(path))


class SqlTests(TestCase):
    @pytest.mark.skipif(
        sys.version_info[:2] < (3, 10), reason="requires Python 3.10"
    )
    def test_query(self):
        self.assertEqual(
            parse("basic").sql,
            "-- pugsql function username_for_id in file <literal> at line 1\n"
            "select username from users where user_id = :user_id",
        )

    @pytest.mark.skipif(
        sys.version_info[:2] < (3, 10), reason="requires Python 3.10"
    )
    def test_extra_comments(self):
        self.assertEqual(
            parse("extra-comments").sql,
            "-- pugsql function foobar in file <literal> at line 1\n"
            "-- some extra commentary\nselect * from foo where bar = :bar",
        )


class BasicTest(TestCase):
    def test_returns_stmt(self):
        self.assertIsInstance(parse("basic"), statement.Statement)

    def test_sets_name(self):
        self.assertEqual(parse("basic").name, "username_for_id")


class OneLinerTest(TestCase):
    def parse(self, path):
        return parse("oneliners/%s" % path)

    def test_name_only_raw(self):
        self.assertIsInstance(self.parse("default").result, statement.Raw)

    def test_name_only_name(self):
        self.assertEqual(self.parse("default").name, "username_for_id")

    def test_short_one(self):
        self.assertIsInstance(self.parse("short-one").result, statement.One)

    def test_long_one(self):
        self.assertIsInstance(self.parse("long-one").result, statement.One)

    def test_short_affected(self):
        self.assertIsInstance(
            self.parse("short-affected").result, statement.Affected
        )

    def test_long_affected(self):
        self.assertIsInstance(
            self.parse("long-affected").result, statement.Affected
        )

    def test_short_many(self):
        self.assertIsInstance(self.parse("short-many").result, statement.Many)

    def test_long_many(self):
        self.assertIsInstance(self.parse("long-many").result, statement.Many)

    def test_long_raw(self):
        self.assertIsInstance(self.parse("long-raw").result, statement.Raw)

    def test_insert(self):
        self.assertIsInstance(self.parse("insert").result, statement.Insert)

    def test_scalar(self):
        self.assertIsInstance(self.parse("scalar").result, statement.Scalar)


class MultilineTest(TestCase):
    def parse(self, path):
        return parse("multiline/%s" % path)

    def test_short_one(self):
        self.assertIsInstance(self.parse("short-one").result, statement.One)

    def test_long_one(self):
        self.assertIsInstance(self.parse("long-one").result, statement.One)

    def test_short_affected(self):
        self.assertIsInstance(
            self.parse("short-affected").result, statement.Affected
        )

    def test_long_affected(self):
        self.assertIsInstance(
            self.parse("long-affected").result, statement.Affected
        )

    def test_short_many(self):
        self.assertIsInstance(self.parse("short-many").result, statement.Many)

    def test_long_many(self):
        self.assertIsInstance(self.parse("long-many").result, statement.Many)

    def test_long_raw(self):
        self.assertIsInstance(self.parse("raw").result, statement.Raw)

    def test_insert(self):
        self.assertIsInstance(self.parse("insert").result, statement.Insert)

    def test_scalar(self):
        self.assertIsInstance(self.parse("scalar").result, statement.Scalar)

    def test_has_commentary(self):
        s = self.parse("has-commentary")
        self.assertIsInstance(s.result, statement.Scalar)
        self.assertEqual(s.name, "has_commentary")

    def test_has_commentary_whitespace(self):
        s = self.parse("has-commentary-whitespace")
        self.assertIsInstance(s.result, statement.Scalar)
        self.assertEqual(s.name, "has_commentary_whitespace")

    def test_doc(self):
        s = self.parse("doc")
        self.assertEqual(
            s.__doc__,
            "This query doesn't do anything but looks good doing it",
        )

    def test_doc_multiline(self):
        s = self.parse("doc-multiline")
        self.assertEqual(
            s.__doc__,
            "This query doesn't do anything,\nbut looks good doing it",
        )


class ParserErrorTest(TestCase):
    def test_no_name(self):
        msg = "Error in <literal>:1:9 - expected a query name."
        with pytest.raises(ParserError, match=msg):
            parser.parse("-- :name \n" "select 1;")

    def test_name_only_extra(self):
        msg = (
            "Error in <literal>:1:14 - encountered "
            "unexpected input after query name."
        )
        with pytest.raises(ParserError, match=msg):
            parser.parse("-- :name foo and some other stuff\n" "select 1")

    def test_extra_after_result_nameline(self):
        msg = (
            "Error in <literal>:1:24 - encountered "
            "unexpected input after result type."
        )
        with pytest.raises(ParserError, match=msg):
            parser.parse("-- :name foo :affected things\n" "select 1")

    def test_unrecognized_keyword_nameline(self):
        msg = "Error in <literal>:1:14 - unrecognized keyword ':wrong'"
        with pytest.raises(ParserError, match=msg):
            parser.parse("-- :name foo :wrong\n" "select 1")

    def test_unrecognized_keyword_resultline(self):
        msg = "Error in <literal>:2:12 - unrecognized keyword ':nope'"
        with pytest.raises(ParserError, match=msg):
            parser.parse("-- :name foo\n" "-- :result :nope\n" "select 1")

    def test_missing_result_type_result_line(self):
        msg = "Error in <literal>:2:11 - expected keyword"
        with pytest.raises(ParserError, match=msg):
            parser.parse("-- :name foo\n" "-- :result \n" "select 1")

    def test_result_type_not_keyword_result_line(self):
        msg = r"Error in <literal>:2:12 - expected keyword"
        with pytest.raises(ParserError, match=msg):
            parser.parse("-- :name foo\n" "-- :result raw\n" "select 1")

    def test_extra_after_result_result_line(self):
        msg = (
            "Error in <literal>:2:16 - encountered unexpected input after "
            "result type"
        )
        with pytest.raises(ParserError, match=msg):
            parser.parse("-- :name foo\n" "-- :result :raw thing\n" "select 1")


class ResultLineWhitespaceTest(TestCase):
    def test_works_leading_whitespace(self):
        s = parser.parse("-- :name foo\n" "--   :result :1\n" "select 1")
        self.assertIsInstance(s.result, statement.One)

    def test_works_trailing_whitespace(self):
        s = parser.parse("-- :name foo\n" "--   :result :1   \n" "select 1")
        self.assertIsInstance(s.result, statement.One)

    def test_works_internal_whitespace(self):
        s = parser.parse(
            "-- :name foo\n" "--   :result     :1   \n" "select 1"
        )
        self.assertIsInstance(s.result, statement.One)


class LegalFunctionNameTest(TestCase):
    def errmsg(self, name):
        return (
            "Error in <literal>:1:10 - '%s' is not a legal Python "
            "function name." % name
        )

    def test_nonalphaunderscore(self):
        with pytest.raises(ParserError, match=self.errmsg("foo#")):
            parser.parse("-- :name foo#\n" "select 1")

    def test_begins_with_number(self):
        with pytest.raises(ParserError, match=self.errmsg("9foo")):
            parser.parse("-- :name 9foo\n" "select 1")

    def test_dashes(self):
        with pytest.raises(ParserError, match=self.errmsg("foo-bar")):
            parser.parse("-- :name foo-bar\n" "select 1")

    def test_numbers(self):
        s = parser.parse("-- :name foo1\n" "select 1")
        self.assertEqual("foo1", s.name)

    def test_underscores(self):
        s = parser.parse("-- :name foo_bar\n" "select 1")
        self.assertEqual("foo_bar", s.name)

    def test_leading_underscores(self):
        s = parser.parse("-- :name _foo_bar\n" "select 1")
        self.assertEqual("_foo_bar", s.name)

    def test_uppercase(self):
        s = parser.parse("-- :name _FOO_BAR\n" "select 1")
        self.assertEqual("_FOO_BAR", s.name)


class BlockCommentTest(TestCase):
    def test_single_line_block_comment_before_name(self):
        s = parser.parse(
            "/* a comment */\n"
            "-- :name foo :one\n"
            "select 1;"
        )
        self.assertEqual("foo", s.name)
        self.assertIsInstance(s.result, statement.One)
        self.assertIn("/* a comment */", s.sql)
        self.assertTrue(s.sql.endswith("select 1;"))

    def test_multiline_block_comment_before_name(self):
        s = parser.parse(
            "/*\n"
            "line 1\n"
            "line 2\n"
            "*/\n"
            "-- :name foo :one\n"
            "select 1;"
        )
        self.assertEqual("foo", s.name)
        self.assertIsInstance(s.result, statement.One)
        self.assertIn("/*\nline 1\nline 2\n*/", s.sql)

    def test_block_and_line_comments_with_blank_lines(self):
        s = parser.parse(
            "/*\n"
            "header\n"
            "*/\n"
            "\n"
            "-- line comment\n"
            "\n"
            "-- :name greet :one\n"
            "/*\n"
            "inner\n"
            "*/\n"
            "select 'hello' as greeting;"
        )
        self.assertEqual("greet", s.name)
        self.assertIsInstance(s.result, statement.One)
        self.assertIn("/*\nheader\n*/", s.sql)
        self.assertIn("-- line comment", s.sql)
        self.assertIn("/*\ninner\n*/", s.sql)

    def test_block_comment_between_metadata_lines(self):
        s = parser.parse(
            "-- :name foo\n"
            "/* note */\n"
            "-- :result :scalar\n"
            "-- :doc docstring\n"
            "select 1;"
        )
        self.assertEqual("foo", s.name)
        self.assertIsInstance(s.result, statement.Scalar)
        self.assertEqual("docstring", s.__doc__)
        self.assertIn("/* note */", s.sql)

    def test_metadata_inside_block_comment_ignored(self):
        s = parser.parse(
            "/*\n"
            "-- :name fake :many\n"
            "-- :result :affected\n"
            "-- :doc fake doc\n"
            "*/\n"
            "-- :name real :one\n"
            "select 1;"
        )
        self.assertEqual("real", s.name)
        self.assertIsInstance(s.result, statement.One)
        self.assertIsNone(s.__doc__)

    def test_multiple_block_comments_on_one_line(self):
        s = parser.parse(
            "/* first */ /* second */\n"
            "-- :name foo :one\n"
            "select 1;"
        )
        self.assertEqual("foo", s.name)
        self.assertIsInstance(s.result, statement.One)

    def test_block_comment_with_trailing_line_comment(self):
        s = parser.parse(
            "/* comment */ -- trailing note\n"
            "-- :name foo :one\n"
            "select 1;"
        )
        self.assertEqual("foo", s.name)
        self.assertIsInstance(s.result, statement.One)

    def test_slash_star_slash_opens_block_comment(self):
        s = parser.parse(
            "/*/\n"
            "still inside comment\n"
            "*/\n"
            "-- :name foo :one\n"
            "select 1;"
        )
        self.assertEqual("foo", s.name)
        self.assertIsInstance(s.result, statement.One)

    def test_line_comment_containing_block_open_does_not_start_block(self):
        s = parser.parse(
            "-- note about /* comments\n"
            "-- :name foo :one\n"
            "select 1;"
        )
        self.assertEqual("foo", s.name)
        self.assertIsInstance(s.result, statement.One)

    def test_sql_between_block_comments_before_name_fails(self):
        with pytest.raises(ValueError, match="Statement must have a name."):
            parser.parse(
                "/* first */ select 0; /* second */\n"
                "-- :name foo :one\n"
                "select 1;"
            )

    def test_sql_after_block_comment_before_name_fails(self):
        with pytest.raises(ValueError, match="Statement must have a name."):
            parser.parse(
                "/* first */ select 0;\n"
                "-- :name foo :one\n"
                "select 1;"
            )

    def test_unterminated_block_comment_before_name_fails(self):
        with pytest.raises(ValueError, match="Statement must have a name."):
            parser.parse(
                "/*\n"
                "unterminated\n"
                "-- :name foo :one\n"
                "select 1;"
            )

    def test_block_comment_only_without_name_fails(self):
        with pytest.raises(ValueError, match="Statement must have a name."):
            parser.parse("/* just a comment */\nselect 1;")

    def test_block_comment_inline_with_sql_after_name(self):
        s = parser.parse(
            "-- :name foo :one\n"
            "/* hint */ select 1;"
        )
        self.assertEqual("foo", s.name)
        self.assertTrue(s.sql.endswith("/* hint */ select 1;"))

    @pytest.mark.skipif(
        sys.version_info[:2] < (3, 10), reason="requires Python 3.10"
    )
    def test_block_comment_preserved_in_sql(self):
        s = parser.parse(
            "/* a comment */\n"
            "-- :name foo :one\n"
            "select 1;"
        )
        self.assertEqual(
            s.sql,
            "-- pugsql function foo in file <literal> at line 1\n"
            "/* a comment */\n"
            "select 1;",
        )
