import doctest
from functools import partial, wraps
from pathlib import Path

import click
import pytest

from click_option_group import (
    AllOptionGroup,
    GroupedOption,
    MutuallyExclusiveOptionGroup,
    OptionGroup,
    RequiredAllOptionGroup,
    RequiredAnyOptionGroup,
    RequiredMutuallyExclusiveOptionGroup,
    optgroup,
)


def test_basic_functionality_first_api(runner):
    @click.command()
    @click.option("--hello")
    @optgroup("Group 1", help="Group 1 description")
    @optgroup.option("--foo1")
    @optgroup.option("--bar1")
    @click.option("--lol")
    @optgroup.group("Group 2", help="Group 2 description")
    @optgroup.option("--foo2")
    @optgroup.option("--bar2")
    @click.option("--goodbye")
    def cli(hello, foo1, bar1, lol, foo2, bar2, goodbye):
        click.echo(f"{foo1},{bar1},{foo2},{bar2}")

    result = runner.invoke(cli, ["--help"])

    assert not result.exception
    assert "Group 1:" in result.output
    assert "Group 1 description" in result.output
    assert "Group 2:" in result.output
    assert "Group 2 description" in result.output

    result = runner.invoke(cli, ["--foo1", "foo1", "--bar1", "bar1", "--foo2", "foo2", "--bar2", "bar2"])

    assert not result.exception
    assert "foo1,bar1,foo2,bar2" in result.output


def test_group_param_name(runner):
    @click.command()
    @optgroup.group("Server", param_name="server")
    @optgroup.option("--server-host", "host", default="localhost")
    @optgroup.option("--port", type=int)
    @optgroup.option("--internal", expose_value=False)
    @click.option("--debug", is_flag=True)
    @click.pass_context
    def cli(ctx, server, debug):
        assert server == {"host": "localhost", "port": 8000}
        assert debug is True
        assert ctx.params == {"host": "localhost", "port": 8000, "debug": True}
        click.echo("connected")

    result = runner.invoke(cli, ["--debug", "--port", "8000", "--internal", "value"])
    assert not result.exception
    assert result.output == "connected\n"


def test_group_param_name_reused(runner):
    group = OptionGroup("Files", param_name="files")

    @group.option("--input")
    @click.command()
    def read(files):
        click.echo(files)

    @click.command()
    @group.option("--output")
    def write(files):
        click.echo(files)

    assert runner.invoke(read, ["--input", "in.txt"]).output == "{'input': 'in.txt'}\n"
    assert runner.invoke(write, []).output == "{'output': None}\n"


def test_group_param_name_conflict(runner):
    @click.command()
    @optgroup("Server", param_name="config")
    @optgroup.option("--port")
    @click.option("--config")
    def cli(config):
        pass

    result = runner.invoke(cli, ["--config", "settings"])
    assert isinstance(result.exception, TypeError)
    assert "config" in str(result.exception)


def test_group_param_name_without_callback(runner):
    cli = OptionGroup("Server", param_name="server").option("--host")(click.Group("cli"))

    @cli.command()
    def status():
        click.echo("ok")

    result = runner.invoke(cli, ["--host", "db", "status"])
    assert not result.exception
    assert result.output == "ok\n"


def test_noname_group(runner):
    @click.command()
    @optgroup()
    @optgroup.option("--foo")
    def cli(foo):
        pass

    result = runner.invoke(cli, ["--help"])
    assert "Options:\n    --foo" in result.output

    @click.command()
    @optgroup(help="Group description")
    @optgroup.option("--foo")
    def cli(foo):
        pass

    result = runner.invoke(cli, ["--help"])
    assert "Group description" in result.output


def test_mix_decl_first_api():
    with pytest.raises(TypeError, match=r"Check decorator position for \['--hello'\]"):

        @click.command()
        @optgroup("Group 1", help="Group 1 description")
        @optgroup.option("--foo")
        @click.option("--hello")
        @optgroup.option("--bar")
        def cli1(**params):
            pass

    with pytest.raises(TypeError, match=r"Check decorator position for \['--hello'\]"):

        @click.command()
        @optgroup("Group 1", help="Group 1 description")
        @click.option("--hello")
        @optgroup.option("--foo")
        @optgroup.option("--bar")
        def cli2(**params):
            pass

    with pytest.raises(TypeError, match=r"Check decorator position for \['--hello2'\]"):

        @click.command()
        @optgroup("Group 1", help="Group 1 description")
        @click.option("--hello1")
        @optgroup.option("--foo")
        @click.option("--hello2")
        @optgroup.option("--bar")
        def cli3(**params):
            pass


def test_missing_group_decl_first_api(runner):
    @click.command()
    @click.option("--hello1")
    @optgroup.option("--foo")
    @optgroup.option("--bar")
    @click.option("--hello2")
    def cli(**params):
        pass

    # FIXME: https://github.com/click-contrib/click-option-group/issues/65
    #  Now we just do not check not attached options for --help
    #  because handle_parse_result is not called in click >=8.1.8 for --help

    # result = runner.invoke(cli, ["--help"])
    #
    # assert result.exception
    # assert isinstance(result.exception, TypeError)
    # assert "Missing option group decorator" in str(result.exc_info[1])
    # assert "--foo" in str(result.exc_info[1])
    # assert "--bar" in str(result.exc_info[1])

    result = runner.invoke(cli, [])

    assert result.exception
    assert isinstance(result.exception, TypeError)
    assert "Missing option group decorator" in str(result.exc_info[1])
    assert "--foo" in str(result.exc_info[1])
    assert "--bar" in str(result.exc_info[1])

    result = runner.invoke(cli, ["--hello1", "hello1"])

    assert result.exception
    assert isinstance(result.exception, TypeError)
    assert "Missing option group decorator" in str(result.exc_info[1])
    assert "--foo" in str(result.exc_info[1])
    assert "--bar" in str(result.exc_info[1])

    result = runner.invoke(cli, ["--foo", "foo"])

    assert result.exception
    assert isinstance(result.exception, TypeError)
    assert "Missing option group decorator" in str(result.exc_info[1])
    assert "--foo" in str(result.exc_info[1])
    assert "--bar" in str(result.exc_info[1])


def test_decorator_errors_for_callback_without_name():
    def func(greeting, **params):
        pass

    with pytest.warns(RuntimeWarning, match=r'The empty option group "Group 1"'):
        optgroup.group("Group 1")(partial(func, "hello"))

    callback = optgroup.option("--foo")(partial(func, "hello"))
    callback = click.option("--bar")(callback)

    with pytest.raises(TypeError, match=r"Check decorator position for \['--bar'\] option"):
        optgroup.option("--baz")(callback)


def test_missing_grouped_options_decl_first_api(runner):
    with pytest.warns(RuntimeWarning, match=r'The empty option group "Group 1"'):

        @click.command()
        @click.option("--hello1")
        @optgroup("Group 1", help="Group 1 description")
        @click.option("--hello2")
        def cli(**params):
            pass

    result = runner.invoke(cli, ["--help"])

    assert not result.exception
    assert "Group 1:" not in result.output
    assert "Group 1 description" not in result.output
    assert "--hello1" in result.output
    assert "--hello2" in result.output


def test_incorrect_option_group_cls():
    with pytest.raises(TypeError, match=r"must be a subclass of 'OptionGroup' class"):

        @click.command()
        @optgroup(cls=object)
        @optgroup.option("--foo")
        def cli(**params):
            pass


def test_option_group_unexpected_arguments():
    with pytest.raises(
        TypeError,
        match=r"'OptionGroup' constructor got an unexpected keyword argument 'oops'",
    ):

        @click.command()
        @optgroup(oops=True)
        @optgroup.option("--foo")
        def cli(**params):
            pass


def test_incorrect_grouped_option_cls():
    @click.command()
    @optgroup()
    @optgroup.option("--foo", cls=GroupedOption)
    def cli1(**params):
        pass

    with pytest.raises(TypeError, match=r"must be a subclass of 'GroupedOption' class"):

        @click.command()
        @optgroup()
        @optgroup.option("--foo", cls=click.Option)
        def cli2(**params):
            pass


def test_option_group_name_help():
    group = OptionGroup()
    assert group.name == ""
    assert group.help == ""

    group = OptionGroup("Group Name", help="Group description")
    assert group.name == "Group Name"
    assert group.help == "Group description"


def test_basic_functionality_second_api(runner):
    group1 = OptionGroup("Group 1", help="Group 1 description")
    group2 = OptionGroup("Group 2", help="Group 2 description")

    @click.command()
    @click.option("--hello")
    @group1.option("--foo1")
    @group1.option("--bar1")
    @click.option("--lol")
    @group2.option("--foo2")
    @group2.option("--bar2")
    @click.option("--goodbye")
    def cli(hello, foo1, bar1, lol, foo2, bar2, goodbye):
        click.echo(f"{foo1},{bar1},{foo2},{bar2}")

    result = runner.invoke(cli, ["--help"])

    assert not result.exception
    assert "Group 1:" in result.output
    assert "Group 1 description" in result.output
    assert "Group 2:" in result.output
    assert "Group 2 description" in result.output

    result = runner.invoke(cli, ["--foo1", "foo1", "--bar1", "bar1", "--foo2", "foo2", "--bar2", "bar2"])

    assert not result.exception
    assert "foo1,bar1,foo2,bar2" in result.output


def test_mix_decl_second_api():
    group1 = OptionGroup("Group 1", help="Group 1 description")

    with pytest.raises(TypeError, match=r"Check decorator position for \['--hello2'\]"):

        @click.command()
        @click.option("--hello1")
        @group1.option("--foo")
        @click.option("--hello2")
        @group1.option("--bar")
        @click.option("--hello3")
        def cli(**params):
            pass


@pytest.mark.parametrize(
    ("group_cls", "env"),
    [
        (RequiredAnyOptionGroup, {"TEST_FOO": "a"}),
        (RequiredAllOptionGroup, {"TEST_FOO": "a", "TEST_BAR": "b"}),
        (AllOptionGroup, {}),
        (MutuallyExclusiveOptionGroup, {}),
        (RequiredMutuallyExclusiveOptionGroup, {"TEST_BAR": "b"}),
    ],
)
def test_validate_group_once_per_parse(runner, group_cls, env):
    checked = []
    parsed = []

    class RecordingGroup(group_cls):
        def handle_parse_result(self, option, ctx, opts):
            parsed.append(option.name)
            super().handle_parse_result(option, ctx, opts)

        def _get_given_option_names(self, ctx, opts):
            checked.append(ctx)
            return super()._get_given_option_names(ctx, opts)

    group = RecordingGroup()

    @click.command()
    @group.option("--foo", envvar="TEST_FOO")
    @group.option("--bar", envvar="TEST_BAR")
    def cli(foo, bar):
        pass

    for _ in range(2):
        result = runner.invoke(cli, [], env={"TEST_FOO": None, "TEST_BAR": None, **env})
        assert not result.exception

    assert parsed == ["foo", "bar", "foo", "bar"]
    assert len(checked) == 2
    assert checked[0] is not checked[1]


def test_recheck_group_after_callback(runner, monkeypatch):
    def set_bar(ctx, param, value):
        monkeypatch.setenv("TEST_BAR", "b")
        return value

    @click.command()
    @optgroup(cls=MutuallyExclusiveOptionGroup)
    @optgroup.option("--foo", callback=set_bar)
    @optgroup.option("--bar", envvar="TEST_BAR")
    def cli(foo, bar):
        pass

    monkeypatch.delenv("TEST_BAR", raising=False)
    result = runner.invoke(cli, ["--foo", "a"])
    assert result.exit_code == 2
    assert "Mutually exclusive options" in result.output


def test_required_any_option_group(runner):
    group = RequiredAnyOptionGroup()
    assert group.name_extra == ["required_any"]

    @click.command()
    @optgroup(cls=RequiredAnyOptionGroup)
    @optgroup.option("--foo")
    @optgroup.option("--bar")
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(cli, ["--help"])
    assert "[required_any]" in result.output

    result = runner.invoke(cli, [])
    assert result.exception
    assert result.exit_code == 2
    assert "At least one of the following options" in result.output
    assert "--foo" in result.output
    assert "--bar" in result.output

    result = runner.invoke(cli, ["--foo", "foo"])
    assert not result.exception
    assert result.exit_code == 0
    assert "foo,None" in result.output

    result = runner.invoke(cli, ["--bar", "bar"])
    assert not result.exception
    assert result.exit_code == 0
    assert "None,bar" in result.output

    result = runner.invoke(cli, ["--foo", "foo", "--bar", "bar"])
    assert not result.exception
    assert result.exit_code == 0
    assert "foo,bar" in result.output


def test_all_option_group(runner):
    group = AllOptionGroup()
    assert group.name_extra == ["all_or_none"]

    @click.command()
    @optgroup.group(cls=AllOptionGroup)
    @optgroup.option("--foo")
    @optgroup.option("--bar")
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(cli, ["--help"])
    assert "[all_or_none]" in result.output

    result = runner.invoke(cli, [])
    assert not result.exception
    assert result.exit_code == 0

    result = runner.invoke(cli, ["--foo", "foo"])
    assert result.exception
    assert result.exit_code == 2
    assert "All options from" in result.output
    assert "should be specified or none should be specified" in result.output
    assert "--foo" in result.output
    assert "--bar" in result.output

    result = runner.invoke(cli, ["--foo", "foo", "--bar", "bar"])
    assert not result.exception
    assert result.exit_code == 0
    assert "foo,bar" in result.output


@pytest.fixture()
def clean_group_env(monkeypatch):
    monkeypatch.delenv("COG_FOO", raising=False)
    monkeypatch.delenv("COG_BAR", raising=False)


@pytest.mark.usefixtures("clean_group_env")
@pytest.mark.parametrize(
    ("group_cls", "args", "env", "exit_code", "output"),
    [
        (AllOptionGroup, ["--foo", "cli"], {"COG_BAR": "env"}, 0, "cli,env"),
        (AllOptionGroup, [], {"COG_FOO": "foo", "COG_BAR": "bar"}, 0, "foo,bar"),
        (AllOptionGroup, ["--bar", "cli"], {"COG_FOO": "env"}, 0, "env,cli"),
        (AllOptionGroup, [], {"COG_FOO": "foo"}, 2, "All options from"),
        (AllOptionGroup, ["--foo", "cli"], {"COG_BAR": ""}, 2, "All options from"),
        (AllOptionGroup, [], {"COG_FOO": "", "COG_BAR": ""}, 0, "None,None"),
        (AllOptionGroup, ["--foo", "cli", "--bar", "cli"], {"COG_FOO": "env"}, 0, "cli,cli"),
        (RequiredAnyOptionGroup, [], {"COG_FOO": "foo"}, 0, "foo,None"),
        (RequiredAllOptionGroup, ["--bar", "cli"], {"COG_FOO": "foo"}, 0, "foo,cli"),
        (MutuallyExclusiveOptionGroup, ["--bar", "cli"], {"COG_FOO": "foo"}, 2, "Mutually exclusive options"),
        (RequiredMutuallyExclusiveOptionGroup, [], {"COG_BAR": "bar"}, 0, "None,bar"),
        (
            RequiredMutuallyExclusiveOptionGroup,
            [],
            {"COG_FOO": "foo", "COG_BAR": "bar"},
            2,
            "Mutually exclusive options",
        ),
        (RequiredMutuallyExclusiveOptionGroup, ["--foo", "cli"], {"COG_FOO": "foo"}, 0, "cli,None"),
    ],
)
def test_option_group_envvars(runner, group_cls, args, env, exit_code, output):
    @click.command()
    @optgroup.group(cls=group_cls)
    @optgroup.option("--foo", envvar="COG_FOO")
    @optgroup.option("--bar", envvar="COG_BAR")
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(cli, args, env=env)
    assert result.exit_code == exit_code
    assert output in result.output


@pytest.mark.usefixtures("clean_group_env")
def test_all_option_group_auto_envvar_prefix(runner):
    @click.command(context_settings={"auto_envvar_prefix": "COG"})
    @optgroup.group(cls=AllOptionGroup)
    @optgroup.option("--foo")
    @optgroup.option("--bar")
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(cli, ["--foo", "cli"], env={"COG_BAR": "env"})
    assert result.exit_code == 0
    assert "cli,env" in result.output


@pytest.mark.usefixtures("clean_group_env")
def test_all_option_group_false_flag_envvar(runner):
    @click.command()
    @optgroup.group(cls=AllOptionGroup)
    @optgroup.option("--foo/--no-foo", envvar="COG_FOO")
    @optgroup.option("--bar")
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(cli, ["--bar", "cli"], env={"COG_FOO": "0"})
    assert result.exit_code == 0
    assert "False,cli" in result.output


@pytest.mark.usefixtures("clean_group_env")
def test_all_option_group_multiple_envvar(runner):
    @click.command()
    @optgroup.group(cls=AllOptionGroup)
    @optgroup.option("--foo", multiple=True, envvar="COG_FOO")
    @optgroup.option("--bar")
    def cli(foo, bar):
        click.echo(f"{','.join(foo)},{bar}")

    result = runner.invoke(cli, ["--bar", "cli"], env={"COG_FOO": "one two"})
    assert result.exit_code == 0
    assert "one,two,cli" in result.output


def test_all_option_group_defaults_do_not_count_as_provided(runner):
    calls = []

    def default():
        calls.append(True)
        return "default"

    @click.command()
    @optgroup.group(cls=AllOptionGroup)
    @optgroup.option("--foo", default=default)
    @optgroup.option("--bar")
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(cli, ["--bar", "cli"])
    assert result.exit_code == 2
    assert calls == []

    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert "default,None" in result.output
    assert calls == [True]


def test_required_all_option_group(runner):
    group = RequiredAllOptionGroup()
    assert group.name_extra == ["required_all"]

    @click.command()
    @optgroup(cls=RequiredAllOptionGroup)
    @optgroup.option("--foo")
    @optgroup.option("--bar")
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(cli, ["--help"])
    assert "[required_all]" in result.output

    result = runner.invoke(cli, [])
    assert result.exception
    assert result.exit_code == 2
    assert "Missing required options from" in result.output
    assert "--foo" in result.output
    assert "--bar" in result.output

    result = runner.invoke(cli, ["--foo", "foo"])
    assert result.exception
    assert result.exit_code == 2
    assert "Missing required options from" in result.output
    assert "--foo" not in result.output
    assert "--bar" in result.output

    result = runner.invoke(cli, ["--bar", "bar"])
    assert result.exception
    assert result.exit_code == 2
    assert "Missing required options from" in result.output
    assert "--foo" in result.output
    assert "--bar" not in result.output

    result = runner.invoke(cli, ["--foo", "foo", "--bar", "bar"])
    assert not result.exception
    assert result.exit_code == 0
    assert "foo,bar" in result.output


def test_tutorial_exclusive_flags_example():
    path = Path(__file__).resolve().parents[1] / "docs" / "tutorial.rst"
    result = doctest.testfile(str(path), module_relative=False)
    assert result.attempted > 0
    assert result.failed == 0


def test_mutually_exclusive_option_group(runner):
    group = MutuallyExclusiveOptionGroup()
    assert group.name_extra == ["mutually_exclusive"]

    @click.command()
    @optgroup(cls=MutuallyExclusiveOptionGroup)
    @optgroup.option("--foo")
    @optgroup.option("--bar")
    @optgroup.option("--spam")
    def cli(foo, bar, spam):
        click.echo(f"{foo},{bar},{spam}")

    result = runner.invoke(cli, ["--help"])
    assert "[mutually_exclusive]" in result.output

    result = runner.invoke(cli, [])
    assert not result.exception
    assert result.exit_code == 0
    assert "None,None,None" in result.output

    result = runner.invoke(cli, ["--foo", "foo", "--bar", "bar"])
    assert result.exception
    assert result.exit_code == 2
    assert "Mutually exclusive options from" in result.output
    assert "cannot be used at the same time" in result.output
    assert "--foo" in result.output
    assert "--bar" in result.output

    result = runner.invoke(cli, ["--foo", "foo", "--spam", "spam"])
    assert result.exception
    assert result.exit_code == 2
    assert "Mutually exclusive options from" in result.output
    assert "cannot be used at the same time" in result.output
    assert "--foo" in result.output
    assert "--spam" in result.output

    result = runner.invoke(cli, ["--bar", "bar", "--spam", "spam"])
    assert result.exception
    assert result.exit_code == 2
    assert "Mutually exclusive options from" in result.output
    assert "cannot be used at the same time" in result.output
    assert "--bar" in result.output
    assert "--spam" in result.output

    result = runner.invoke(cli, ["--foo", "foo"])
    assert not result.exception
    assert result.exit_code == 0
    assert "foo,None,None" in result.output

    result = runner.invoke(cli, ["--bar", "bar"])
    assert not result.exception
    assert result.exit_code == 0
    assert "None,bar,None" in result.output

    result = runner.invoke(cli, ["--spam", "spam"])
    assert not result.exception
    assert result.exit_code == 0
    assert "None,None,spam" in result.output


def test_required_mutually_exclusive_option_group(runner):
    group = RequiredMutuallyExclusiveOptionGroup()
    assert group.name_extra == ["mutually_exclusive", "required"]

    @click.command()
    @optgroup(cls=RequiredMutuallyExclusiveOptionGroup)
    @optgroup.option("--foo")
    @optgroup.option("--bar")
    @optgroup.option("--spam")
    def cli(foo, bar, spam):
        click.echo(f"{foo},{bar},{spam}")

    result = runner.invoke(cli, ["--help"])
    assert "[mutually_exclusive, required]" in result.output

    result = runner.invoke(cli, [])
    assert result.exception
    assert result.exit_code == 2
    assert "Missing one of the required mutually exclusive options" in result.output
    assert "--foo" in result.output
    assert "--bar" in result.output
    assert "--spam" in result.output


@pytest.mark.parametrize(
    "cls",
    [
        RequiredAnyOptionGroup,
        RequiredAllOptionGroup,
        MutuallyExclusiveOptionGroup,
        RequiredMutuallyExclusiveOptionGroup,
    ],
)
def test_forbidden_option_attrs(cls):
    with pytest.raises(
        TypeError,
        match=f"'required' attribute is not allowed for '{cls.__name__}' option `foo'",
    ):

        @click.command()
        @optgroup(cls=cls)
        @optgroup.option("--foo", required=True)
        @optgroup.option("--bar")
        def cli(foo):
            pass


def test_subcommand_first_api(runner):
    @click.group()
    @optgroup("Group 1", help="Group 1 description")
    @optgroup.option("--foo")
    @optgroup.option("--bar")
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    @cli.command()
    @optgroup("Group 2", help="Group 2 description")
    @optgroup.option("--foo")
    @optgroup.option("--bar")
    def command(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(cli, ["--help"])

    assert not result.exception
    assert "Group 1:" in result.output
    assert "Group 1 description" in result.output
    assert "--foo" in result.output
    assert "--bar" in result.output

    result = runner.invoke(cli, ["command", "--help"])

    assert not result.exception

    assert "Group 2:" in result.output
    assert "Group 2 description" in result.output
    assert "--foo" in result.output
    assert "--bar" in result.output

    result = runner.invoke(
        cli,
        ["--foo", "foo", "--bar", "bar", "command", "--foo", "foo1", "--bar", "bar1"],
    )

    assert not result.exception
    assert "foo,bar\nfoo1,bar1" in result.output


def test_subcommand_mix_decl_first_api():
    with pytest.raises(TypeError, match=r"Check decorator position for \['--hello'\] option in 'cli1'"):

        @click.group()
        @optgroup("Group 1", help="Group 1 description")
        @optgroup.option("--foo")
        @click.option("--hello")
        @optgroup.option("--bar")
        def cli1(**params):
            pass

        @cli1.command()
        @optgroup("Group 2", help="Group 2 description")
        @optgroup.option("--foo")
        @optgroup.option("--bar")
        def command1(**params):
            pass

    with pytest.raises(
        TypeError,
        match=r"Check decorator position for \['--hello'\] option in 'command2'",
    ):

        @click.group()
        @optgroup("Group 1", help="Group 1 description")
        @optgroup.option("--foo")
        @optgroup.option("--bar")
        def cli2(**params):
            pass

        @cli2.command()
        @optgroup("Group 2", help="Group 2 description")
        @optgroup.option("--foo")
        @click.option("--hello")
        @optgroup.option("--bar")
        def command2(**params):
            pass


def test_subcommand_second_api(runner):
    group = OptionGroup("Group", help="Group description")

    @click.group()
    @group.option("--foo1")
    @group.option("--bar1")
    def cli(foo1, bar1):
        click.echo(f"{foo1},{bar1}")

    @cli.command()
    @group.option("--foo2")
    @group.option("--bar2")
    def command(foo2, bar2):
        click.echo(f"{foo2},{bar2}")

    result = runner.invoke(cli, ["--help"])

    assert not result.exception
    assert "Group:" in result.output
    assert "Group description" in result.output
    assert "--foo1" in result.output
    assert "--bar1" in result.output

    result = runner.invoke(cli, ["command", "--help"])

    assert not result.exception

    assert "Group:" in result.output
    assert "Group description" in result.output
    assert "--foo2" in result.output
    assert "--bar2" in result.output

    result = runner.invoke(
        cli,
        [
            "--foo1",
            "foo1",
            "--bar1",
            "bar1",
            "command",
            "--foo2",
            "foo2",
            "--bar2",
            "bar2",
        ],
    )

    assert not result.exception
    assert "foo1,bar1\nfoo2,bar2" in result.output


def test_group_context_second_api(runner):
    group = OptionGroup("My Group")

    @click.command()
    @group.option("--foo1")
    @group.option("--bar1")
    def cli1(foo1, bar1):
        click.echo(f"{foo1},{bar1}")

    @click.command()
    @group.option("--foo2")
    @group.option("--bar2")
    def cli2(foo2, bar2):
        click.echo(f"{foo2},{bar2}")

    result = runner.invoke(cli1, ["--help"])
    assert not result.exception
    assert "My Group:" in result.output
    assert "--foo1" in result.output
    assert "--bar1" in result.output

    result = runner.invoke(cli2, ["--help"])
    assert not result.exception
    assert "My Group:" in result.output
    assert "--foo2" in result.output
    assert "--bar2" in result.output

    result = runner.invoke(cli1, ["--foo1", "foo1", "--bar1", "bar1"])
    assert not result.exception
    assert "foo1,bar1" in result.output

    result = runner.invoke(cli2, ["--foo2", "foo2", "--bar2", "bar2"])
    assert not result.exception
    assert "foo2,bar2" in result.output


def test_subcommand_mix_decl_second_api():
    group = OptionGroup()

    with pytest.raises(TypeError, match=r"Check decorator position for \['--hello'\] option in 'cli1'"):

        @click.group()
        @group.option("--foo")
        @click.option("--hello")
        @group.option("--bar")
        def cli1(**params):
            pass

        @cli1.command()
        @group.option("--foo")
        @group.option("--bar")
        def command1(**params):
            pass

    with pytest.raises(
        TypeError,
        match=r"Check decorator position for \['--hello'\] option in 'command2'",
    ):

        @click.group()
        @group.option("--foo")
        @group.option("--bar")
        def cli2(**params):
            pass

        @cli2.command()
        @group.option("--foo")
        @click.option("--hello")
        @group.option("--bar")
        def command2(**params):
            pass


def test_command_first_api(runner):
    @optgroup("Group 1")
    @optgroup.option("--foo")
    @optgroup.option("--bar")
    @click.command()
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(cli, ["--help"])
    assert not result.exception
    assert "Group 1:" in result.output
    assert "--foo" in result.output
    assert "--bar" in result.output

    result = runner.invoke(cli, ["--foo", "foo", "--bar", "bar"])
    assert not result.exception
    assert "foo,bar" in result.output


def test_hidden_option(runner):
    @click.command()
    @click.option("--hello")
    @optgroup("Group 1", help="Group 1 description")
    @optgroup.option("--foo1")
    @optgroup.option("--bar1", hidden=True)
    @click.option("--goodbye")
    def cli(hello, foo1, bar1, goodbye):
        click.echo(f"{foo1},{bar1}")

    result = runner.invoke(cli, ["--help"])

    assert not result.exception
    assert "Group 1:" in result.output
    assert "Group 1 description" in result.output
    assert "bar1" not in result.output

    result = runner.invoke(
        cli,
        [
            "--foo1",
            "foo1",
            "--bar1",
            "bar1",
        ],
    )

    assert not result.exception
    assert "foo1,bar1" in result.output

    with pytest.raises(
        TypeError,
        match="'hidden' attribute is not allowed for 'RequiredAllOptionGroup' option `bar'",
    ):

        @click.command()
        @optgroup(cls=RequiredAllOptionGroup)
        @optgroup.option("--foo")
        @optgroup.option("--bar", hidden=True)
        def cli(foo, bar):
            click.echo(f"{foo},{bar}")

    @click.command()
    @optgroup(cls=RequiredAnyOptionGroup)
    @optgroup.option("--foo", hidden=True)
    @optgroup.option("--bar", hidden=True)
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(
        cli,
    )
    assert isinstance(result.exception, TypeError)
    assert "Need at least one non-hidden" in str(result.exception)

    @click.command()
    @optgroup("Group 1", help="Group 1 description")
    @optgroup.option("--foo", hidden=True)
    @optgroup.option("--bar", hidden=True)
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(cli, ["--help"])
    assert not result.exception
    assert "Group 1" not in result.output

    @click.command()
    @optgroup("Group 1", help="Group 1 description", hidden=True)
    @optgroup.option("--foo")
    @optgroup.option("--bar")
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(cli, ["--help"])
    assert not result.exception
    assert "Group 1" not in result.output
    assert "foo" not in result.output
    assert "bar" not in result.output

    @click.command()
    @optgroup("Group 1", help="Group 1 description", hidden=True)
    @optgroup.option("--foo", hidden=False)  # override hidden of group
    @optgroup.option("--bar")
    def cli(foo, bar):
        click.echo(f"{foo},{bar}")

    result = runner.invoke(cli, ["--help"])
    assert not result.exception
    assert "Group 1" in result.output
    assert "foo" in result.output
    assert "bar" not in result.output


@pytest.mark.parametrize(
    ("param_decls", "options", "output"),
    [
        ((), ["--help"], "--help"),
        (("-h", "--help"), ["-h"], "-h, --help"),
        (("-h", "--help"), ["--help"], "-h, --help"),
    ],
)
def test_help_option(runner, param_decls, options, output):
    @click.command()
    @optgroup("Help Options")
    @optgroup.help_option(*param_decls)
    def cli() -> None:
        click.echo("Running command.")

    result = runner.invoke(cli)
    assert not result.exception
    assert "Running command." in result.output
    assert "Usage:" not in result.output

    result = runner.invoke(cli, options)
    assert not result.exception
    assert "Running command." not in result.output
    assert "Usage:" in result.output
    assert output in result.output


@pytest.mark.parametrize(
    ("group_cls", "valid_args", "output"),
    [
        (AllOptionGroup, ["--host", "db", "--port", "5432"], "db:5432"),
        (RequiredAllOptionGroup, ["--host", "db", "--port", "5432"], "db:5432"),
        (RequiredAnyOptionGroup, ["--host", "db"], "db:None"),
        (MutuallyExclusiveOptionGroup, ["--host", "db"], "db:None"),
        (RequiredMutuallyExclusiveOptionGroup, ["--host", "db"], "db:None"),
    ],
)
def test_group_help_does_not_participate_in_validation(runner, group_cls, valid_args, output):
    @click.command()
    @optgroup.group("Connection", cls=group_cls)
    @optgroup.help_option("-h", "--help")
    @optgroup.option("--host")
    @optgroup.option("--port", type=int)
    def cli(host, port):
        click.echo(f"{host}:{port}")

    for args in (["-h"], ["--host", "db", "--port", "not-an-int", "--help"]):
        result = runner.invoke(cli, args)
        assert result.exit_code == 0, result.output
        assert "Connection:" in result.output
        assert "-h, --help" in result.output

    result = runner.invoke(cli, valid_args)
    assert result.exit_code == 0, result.output
    assert result.output.strip() == output


def test_group_help_with_named_callback_argument(runner):
    @click.command()
    @optgroup.group("Connection", cls=RequiredAllOptionGroup, param_name="connection")
    @optgroup.help_option("-h", "--help")
    @optgroup.option("--host")
    @optgroup.option("--port", type=int)
    def cli(connection):
        assert connection == {"host": "db", "port": 5432}
        click.echo("connected")

    result = runner.invoke(cli, ["--host", "db", "--port", "5432"])
    assert result.exit_code == 0, result.output
    assert result.output == "connected\n"

    result = runner.invoke(cli, ["--host", "db"])
    assert result.exit_code == 2, result.output
    assert "'--port'" in result.output
    assert "'--help'" not in result.output


def test_wrapped_functions(runner):
    def make_z():
        """A unified option interface for making a `z`."""

        def decorator(f):
            @optgroup.group("Group xyz")
            @optgroup.option("-x", type=int)
            @optgroup.option("-y", type=int)
            @wraps(f)
            def new_func(*args, x=0, y=0, **kwargs):
                # Here we handle every detail about how to make a `z` from the given options
                f(*args, z=x + y, **kwargs)

            return new_func

        return decorator

    def make_c():
        """A unified option interface for making a `c`."""

        def decorator(f):
            @optgroup.group("Group abc")
            @optgroup.option("-a", type=int)
            @optgroup.option("-b", type=int)
            @wraps(f)
            def new_func(*args, a=0, b=0, **kwargs):
                # Here we do the same, but for another object `c` (and many others to come)
                f(*args, c=a * b, **kwargs)

            return new_func

        return decorator

    # Here I want to create a script that has a commen UI to make a `z`.
    # I want to reuse a common set of options for how to make a `z` and don't want
    # to sweat the details. Also, I've decided that I also want a `c` for this script.
    @click.command()
    @make_z()
    @make_c()
    def f(z, c):
        print(z, c)  # noqa: T201

    # Test
    result = runner.invoke(f, ["--help"])
    assert "Group xyz" in result.output
    assert "-x" in result.output
    assert "-y" in result.output
    assert "Group abc" in result.output
    assert "-a" in result.output
    assert "-b" in result.output


def test_mutually_exclusive_option_group_shared_param_name(runner):
    @click.command()
    @optgroup.group("Output format", cls=MutuallyExclusiveOptionGroup)
    @optgroup.option("--text", "-t", "output_format", flag_value="text", default=True)
    @optgroup.option("--json", "-j", "output_format", flag_value="json")
    def f(output_format):
        click.echo(f"format={output_format}")

    result = runner.invoke(f, [])
    assert result.exit_code == 0
    assert result.output == "format=text\n"

    result = runner.invoke(f, ["--text"])
    assert result.exit_code == 0
    assert result.output == "format=text\n"

    result = runner.invoke(f, ["--json"])
    assert result.exit_code == 0
    assert result.output == "format=json\n"

    result = runner.invoke(f, ["--text", "-t"])
    assert result.exit_code == 0
    assert result.output == "format=text\n"

    result = runner.invoke(f, ["--text", "--json"])
    assert result.exit_code == 2
    assert "Mutually exclusive options from 'Output format' option group" in result.output
    assert "--text" in result.output
    assert "--json" in result.output

    result = runner.invoke(f, ["-t", "-j"])
    assert result.exit_code == 2
    assert "--text" in result.output
    assert "--json" in result.output


@pytest.mark.usefixtures("clean_group_env")
def test_mutually_exclusive_option_group_shared_param_name_envvar(runner):
    @click.command()
    @optgroup.group("Output format", cls=MutuallyExclusiveOptionGroup)
    @optgroup.option("--text", "-t", "output_format", flag_value="text", envvar="COG_TEXT")
    @optgroup.option("--json", "-j", "output_format", flag_value="json", envvar="COG_JSON")
    def f(output_format):
        click.echo(f"format={output_format}")

    result = runner.invoke(f, [], env={"COG_TEXT": "1", "COG_JSON": "1"})
    assert result.exit_code == 2
    assert "--text" in result.output
    assert "--json" in result.output

    result = runner.invoke(f, ["--json"], env={"COG_TEXT": "1"})
    assert result.exit_code == 2
    assert "--text" in result.output
    assert "--json" in result.output

    result = runner.invoke(f, ["--json"], env={"COG_JSON": "1"})
    assert result.exit_code == 0
    assert result.output == "format=json\n"


def test_required_mutually_exclusive_option_group_shared_param_name(runner):
    @click.command()
    @optgroup.group("Output format", cls=RequiredMutuallyExclusiveOptionGroup)
    @optgroup.option("--text", "-t", "output_format", flag_value="text")
    @optgroup.option("--json", "-j", "output_format", flag_value="json")
    def f(output_format):
        click.echo(f"format={output_format}")

    result = runner.invoke(f, [])
    assert result.exit_code == 2
    assert "Missing one of the required mutually exclusive options" in result.output
    assert "--text" in result.output
    assert "--json" in result.output

    result = runner.invoke(f, ["--json"])
    assert result.exit_code == 0
    assert result.output == "format=json\n"

    result = runner.invoke(f, ["--text", "--json"])
    assert result.exit_code == 2
    assert "cannot be used at the same time" in result.output
    assert "--text" in result.output
    assert "--json" in result.output
