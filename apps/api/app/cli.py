import asyncio

import typer
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.domains.auth import AuthService, User, UserRole
from app.domains.credits import CreditService, CreditTransactionType

cli = typer.Typer(help="Admin commands for AI Lecture Studio.")


@cli.command("seed-admin")
def seed_admin() -> None:
    """Create the initial admin account from .env if it isn't present yet."""

    async def _run() -> None:
        async with AsyncSessionLocal() as db:
            email = settings.FIRST_ADMIN_EMAIL.lower().strip()
            existing = await db.execute(select(User).where(User.email == email))
            if existing.scalar_one_or_none():
                typer.echo(f"Admin '{email}' already exists.")
                return
            user = await AuthService.create_user(
                db,
                email=email,
                password=settings.FIRST_ADMIN_PASSWORD,
                full_name=settings.FIRST_ADMIN_NAME,
                role=UserRole.ADMIN,
                initial_credits=1000,
            )
            typer.echo(f"Created admin '{user.email}' with {user.credit_balance} credits.")

    asyncio.run(_run())


@cli.command("create-user")
def create_user(
    email: str = typer.Option(..., "--email", "-e"),
    password: str = typer.Option(..., "--password", "-p"),
    name: str = typer.Option("", "--name", "-n"),
    credits: int = typer.Option(100, "--credits", "-c"),
    admin: bool = typer.Option(False, "--admin"),
) -> None:
    async def _run() -> None:
        async with AsyncSessionLocal() as db:
            user = await AuthService.create_user(
                db,
                email=email,
                password=password,
                full_name=name,
                role=UserRole.ADMIN if admin else UserRole.USER,
                initial_credits=credits,
            )
            typer.echo(
                f"Created {user.role.value} '{user.email}' "
                f"(id={user.id}, credits={user.credit_balance})."
            )

    asyncio.run(_run())


@cli.command("grant-credits")
def grant_credits(
    email: str = typer.Option(..., "--email", "-e"),
    amount: int = typer.Option(..., "--amount", "-a"),
    note: str = typer.Option("CLI credit grant", "--note"),
) -> None:
    async def _run() -> None:
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(User).where(User.email == email.lower().strip()))
            user = result.scalar_one_or_none()
            if not user:
                typer.echo(f"User '{email}' not found.", err=True)
                raise typer.Exit(code=1)
            tx = await CreditService.adjust_credits(
                db,
                user_id=user.id,
                amount=amount,
                tx_type=(
                    CreditTransactionType.ADMIN_GRANT
                    if amount > 0
                    else CreditTransactionType.ADMIN_DEDUCT
                ),
                description=note,
            )
            await db.commit()
            typer.echo(f"Updated '{email}': {amount:+d} -> balance={tx.balance_after}.")

    asyncio.run(_run())


if __name__ == "__main__":
    cli()
