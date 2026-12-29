import random
import string
from typing import Any, Callable, List, NoReturn, Tuple

import click

FAKE_OPT_NAME_LEN = 30


def get_callback_and_params(func: Any) -> Tuple[Callable[..., Any], List[click.Parameter]]:
    """Returns callback function and its parameters list

    :param func: decorated function or click Command
    :return: (callback, params)
    """
    if isinstance(func, click.Command):
        params = func.params
        func = func.callback
    else:
        params = getattr(func, "__click_params__", [])

    func = resolve_wrappers(func)
    return func, params


def get_fake_option_name(name_len: int = FAKE_OPT_NAME_LEN, prefix: str = "fake") -> str:
    return f"--{prefix}-" + "".join(random.choices(string.ascii_lowercase, k=name_len))


def raise_mixing_decorators_error(wrong_option: click.Parameter, callback: Callable[..., Any]) -> NoReturn:
    error_hint = wrong_option.opts or [wrong_option.name]
    callback_name = getattr(callback, "__name__", repr(callback))

    msg = f"Grouped options must not be mixed with regular parameters while adding by decorator. Check decorator position for {error_hint} option in '{callback_name}'."
    raise TypeError(msg)


def resolve_wrappers(f: Any) -> Any:
    """Get the underlying function behind any level of function wrappers."""
    return resolve_wrappers(f.__wrapped__) if hasattr(f, "__wrapped__") else f
