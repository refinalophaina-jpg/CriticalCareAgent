"""Rich console rendering for the CLI."""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from criticalcare.models.pharmacotherapy import ClinicalResponse


def render_response(console: Console, response: ClinicalResponse) -> None:
    if response.degraded_mode:
        console.print(
            Panel(
                Text(
                    "DEGRADED MODE — Antigravity offline; using emergency-cache evidence.",
                    style="bold yellow",
                ),
                border_style="yellow",
            )
        )

    console.print(Panel(response.query_summary, title="Query", border_style="cyan"))

    rec = response.drug_recommendation
    rec_table = Table(show_header=False, box=None)
    rec_table.add_row("Drug", f"[bold]{rec.name}[/bold]")
    rec_table.add_row("Dose", rec.dose)
    rec_table.add_row("Route", rec.route)
    rec_table.add_row("Frequency", rec.frequency)
    if rec.duration:
        rec_table.add_row("Duration", rec.duration)
    if rec.infusion_details:
        rec_table.add_row("Infusion", rec.infusion_details)
    console.print(Panel(rec_table, title="Recommendation", border_style="green"))

    if response.renal_adjustment:
        ra = response.renal_adjustment
        console.print(
            Panel(
                f"Adjusted: [bold]{ra.adjusted_dose}[/bold] {ra.adjusted_frequency}\n"
                f"Rationale: {ra.rationale}\nSource: {ra.source}",
                title="Renal Adjustment",
                border_style="blue",
            )
        )
    if response.hepatic_adjustment:
        ha = response.hepatic_adjustment
        console.print(
            Panel(
                f"Class: [bold]{ha.child_pugh_class}[/bold] | "
                f"Adjusted: {ha.adjusted_dose}\n"
                f"Rationale: {ha.rationale}",
                title="Hepatic Adjustment",
                border_style="blue",
            )
        )

    if response.monitoring.efficacy_markers or response.monitoring.safety_markers:
        m = response.monitoring
        lines: list[str] = []
        if m.efficacy_markers:
            lines.append(f"[cyan]Efficacy:[/cyan] {', '.join(m.efficacy_markers)}")
        if m.safety_markers:
            lines.append(f"[yellow]Safety:[/yellow] {', '.join(m.safety_markers)}")
        for tdm in m.tdm_targets:
            lines.append(
                f"[magenta]TDM:[/magenta] {tdm.parameter} target {tdm.target_value} "
                f"({tdm.monitoring_frequency})"
            )
        console.print(Panel("\n".join(lines), title="Monitoring", border_style="magenta"))

    if response.interactions:
        itable = Table(title="Drug Interactions")
        itable.add_column("Drug")
        itable.add_column("Severity")
        itable.add_column("Mechanism")
        itable.add_column("Management")
        for interaction in response.interactions:
            color = {
                "contraindicated": "bold red",
                "major": "red",
                "moderate": "yellow",
                "minor": "white",
            }.get(interaction.severity, "white")
            itable.add_row(
                interaction.perpetrator_drug,
                f"[{color}]{interaction.severity}[/{color}]",
                interaction.mechanism,
                interaction.management,
            )
        console.print(itable)

    for flag in response.safety_flags:
        color = {"critical": "bold red", "warning": "yellow", "advisory": "blue"}[flag.severity]
        console.print(
            Panel(
                f"[{color}]{flag.flag_type.upper()}[/{color}] ({flag.source})\n"
                f"{flag.detail}\nAction: {flag.action_required}",
                title=f"Safety Flag — {flag.severity}",
                border_style=color.split()[-1],
            )
        )

    if response.citations:
        ctable = Table(title="Citations")
        ctable.add_column("#", width=3)
        ctable.add_column("Source")
        ctable.add_column("Type")
        ctable.add_column("Year")
        for i, c in enumerate(response.citations, 1):
            ctable.add_row(str(i), c.source, c.evidence_type, str(c.year or "—"))
        console.print(ctable)

    console.print(
        Panel(
            f"[bold]Uncertainty:[/bold] {response.uncertainty}\n\n"
            f"[bold]Self-critique ({response.self_critique.confidence} confidence):[/bold]\n"
            f"  Missed interactions: {response.self_critique.missed_interactions}\n"
            f"  Evidence gaps: {response.self_critique.evidence_gaps}\n"
            f"  Patient-specific safety: {response.self_critique.safety_concerns_for_this_patient}",
            title="Reasoning Notes",
            border_style="dim",
        )
    )

    console.print(Text(response.disclaimer, style="dim italic"))
    if response.latency_ms is not None:
        console.print(Text(f"({response.latency_ms:.0f} ms)", style="dim"))
