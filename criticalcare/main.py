"""Typer CLI entry point.

Two modes:
- `criticalcare query "..."` — single-shot query
- `criticalcare interactive` — multi-turn REPL with conversation buffer
"""

import asyncio
import sys
import uuid

import typer
from rich.console import Console
from rich.panel import Panel

from criticalcare.config import settings
from criticalcare.reasoning.chain import PharmacotherapyReasoningChain
from criticalcare.utils.conversation_buffer import ConversationBuffer
from criticalcare.utils.formatting import render_response

app = typer.Typer(
    name="criticalcare",
    help="Pharmacotherapy decision support for the acute care continuum (ED -> ICU).",
    no_args_is_help=True,
)


@app.command()
def query(
    text: str = typer.Argument(..., help="Free-text clinical query"),
    debug: bool = typer.Option(False, "--debug", help="Show raw reasoning + timings"),
) -> None:
    """Run a single pharmacotherapy query."""
    console = Console()
    chain = PharmacotherapyReasoningChain()
    try:
        response = asyncio.run(chain.run(text))
    except Exception as e:
        console.print(Panel(f"[bold red]Error:[/bold red] {e}", border_style="red"))
        sys.exit(1)
    render_response(console, response)
    if debug and response.raw_reasoning:
        console.print(Panel(response.raw_reasoning, title="Raw reasoning", border_style="dim"))


@app.command()
def interactive(
    session_id: str = typer.Option(None, "--session", help="Session ID for multi-turn"),
) -> None:
    """REPL for iterative pharmacotherapy questions on the same patient."""
    console = Console()
    sid = session_id or uuid.uuid4().hex[:8]
    chain = PharmacotherapyReasoningChain()
    buffer = ConversationBuffer(session_id=sid)

    console.print(
        Panel(
            f"Session [bold]{sid}[/bold] — type your query. Empty line exits.",
            title="CriticalCareAgent",
            border_style="cyan",
        )
    )

    while True:
        try:
            text = console.input("[bold cyan]>[/bold cyan] ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            break
        try:
            response = asyncio.run(chain.run(text, conversation=buffer))
        except Exception as e:
            console.print(Panel(f"[bold red]Error:[/bold red] {e}", border_style="red"))
            continue
        render_response(console, response)


@app.command()
def health() -> None:
    """Probe LLM provider + Antigravity reachability."""
    from criticalcare.llm.factory import get_provider
    from criticalcare.retrieval.antigravity import AntigravityProvider

    console = Console()
    provider = get_provider()
    ag = AntigravityProvider()
    ag_ok = asyncio.run(ag.is_available())

    console.print(
        Panel(
            f"LLM provider: [bold]{provider.name}[/bold] ({provider.model})\n"
            f"Antigravity at {settings.antigravity_url}: "
            + ("[green]reachable[/green]" if ag_ok else "[red]unreachable[/red]"),
            title="Health",
            border_style="green" if ag_ok else "yellow",
        )
    )


if __name__ == "__main__":
    app()
