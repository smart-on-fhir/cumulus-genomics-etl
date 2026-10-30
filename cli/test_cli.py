"""Verify command selection and argument forwarding."""

from unittest import mock

import pytest

from cli import __main__, header_cli, variant_cli


@pytest.mark.parametrize(
    "command,module", [("headers", "header_cli"), ("variants", "variant_cli")]
)
def test_dispatch(command, module):
    handler = {"header_cli": header_cli, "variant_cli": variant_cli}[module]
    args = ["--vcf-path", "input.vcf.gz", "--persist-path", "output"]
    with mock.patch.object(handler, "main") as run:
        assert __main__.main([command, *args]) == run.return_value
    run.assert_called_once_with(["--log-level", "INFO", *args])


@pytest.mark.parametrize(
    "command,module", [("headers", "header_cli"), ("variants", "variant_cli")]
)
def test_command_help_is_forwarded(command, module):
    handler = {"header_cli": header_cli, "variant_cli": variant_cli}[module]
    with mock.patch.object(handler, "main") as run:
        __main__.main([command, "--help"])
    run.assert_called_once_with(["--log-level", "INFO", "--help"])


@pytest.mark.parametrize("args", [[], ["unknown"]])
def test_invalid_command(args):
    with pytest.raises(SystemExit) as error:
        __main__.main(args)
    assert error.value.code == 2


def test_help(capsys):
    with pytest.raises(SystemExit) as error:
        __main__.main(["--help"])
    assert error.value.code == 0
    output = capsys.readouterr().out
    assert "headers" in output
    assert "variants" in output
