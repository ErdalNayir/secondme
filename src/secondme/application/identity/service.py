"""IdentityService — accounts, sessions, access tokens, workspaces and members.

Rules:
  * The first account ever created becomes admin (and claims the data of a
    pre-multi-user install). Later sign-ups need ALLOW_SIGNUP or an admin.
  * Every user has a personal workspace; team workspaces are shared with roles
    owner / editor / viewer. Only owners manage members and model providers.
  * Personal access tokens (smt_...) are for Claude Code, VS Code and the runner;
    only their SHA-256 is stored.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from uuid import uuid4

from corewishlib.exceptions import (
    AuthenticationException,
    AuthorizationException,
    BusinessException,
    ConflictException,
    NotFoundException,
)
from corewishlib.utils import utc_now_naive

from secondme.application.common.scope import ROLE_OWNER, ROLES, Scope
from secondme.domain.entities import ApiToken, Membership, User, Workspace
from secondme.domain.entities.identity import KIND_PERSONAL, KIND_TEAM
from secondme.domain.repositories import MembershipRepository, TokenRepository, UserRepository, WorkspaceRepository

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LEGACY_WORKSPACE_ID = "legacy"


class IdentityService:
    def __init__(
        self,
        users: UserRepository,
        workspaces: WorkspaceRepository,
        memberships: MembershipRepository,
        tokens: TokenRepository,
        security,  # module-like: password_hasher, jwt_manager(), new_access_token(), hash_token()
        allow_signup: bool,
        on_workspace_created: Callable[[Scope], Awaitable[None]] | None = None,
    ):
        self._users = users
        self._workspaces = workspaces
        self._memberships = memberships
        self._tokens = tokens
        self._security = security
        self._allow_signup = allow_signup
        self._on_workspace_created = on_workspace_created
        self.audit = None  # AuditLog (set by the container)
        self.notifier = None  # Notifier (set by the container)

    async def _audit(self, action: str, target: str = "", outcome: str = "ok", **kwargs) -> None:
        if self.audit:
            await self.audit.record(action, target, outcome, **kwargs)

    async def _notify(self, user_id: str, level: str, title: str, body: str = "", link: str = "", **kwargs) -> None:
        if self.notifier:
            await self.notifier.notify(user_id, level, title, body, link, **kwargs)

    async def _personal_workspace_id(self, user_id: str) -> str:
        memberships = await self._memberships.for_user(user_id)
        workspaces = await self._workspaces.list_by_ids([m.workspace_id for m in memberships])
        return next((w.id for w in workspaces if w.kind == KIND_PERSONAL), "")

    # -- accounts -------------------------------------------------------------

    async def has_users(self) -> bool:
        return await self._users.count() > 0

    async def register(self, email: str, password: str, name: str = "", by_admin: bool = False) -> User:
        email = email.strip().lower()
        if not EMAIL.match(email):
            raise BusinessException("Enter a valid email address")
        if len(password) < 8:
            raise BusinessException("Password must be at least 8 characters")
        first = not await self.has_users()
        if not (first or by_admin or self._allow_signup):
            raise AuthorizationException("Sign-up is closed — ask an admin to create your account")
        if await self._users.get_by_email(email):
            raise ConflictException("An account with this email already exists")

        user = User(id=str(uuid4()), email=email, name=name.strip() or email.split("@")[0],
                    password_hash=self._security.password_hasher.hash_password(password), is_admin=first)
        await self._users.add(user)
        await self._create_personal_workspace(user, claim_legacy=first)
        await self._audit("user_created" if by_admin else "user_registered", email, workspace_id="",
                          **({} if by_admin else {"actor_id": user.id, "actor_email": email}))
        return user

    async def login(self, email: str, password: str) -> User:
        user = await self._users.get_by_email(email)
        if not user or not user.is_active or not self._security.password_hasher.verify_password(password, user.password_hash):
            if user is None:  # unknown account: system log only (admins)
                await self._audit("login_failed", email[:300], "failed", workspace_id="", reason="unknown account")
            else:
                workspace_id = await self._personal_workspace_id(user.id)
                reason = "account disabled" if not user.is_active else "wrong password"
                await self._audit("login_failed", user.email, "failed", workspace_id=workspace_id, actor_id=user.id,
                                  actor_email=user.email, reason=reason)
                await self._notify(user.id, "warning", "Failed sign-in to your account",
                                   f"Someone tried to sign in with a wrong password ({reason}). "
                                   "If it wasn't you, change your password.", "#/account",
                                   workspace_id=workspace_id, dedupe_minutes=15)
            raise AuthenticationException("Wrong email or password")
        user.last_login_at = utc_now_naive()
        await self._users.update(user)
        await self._audit("login", user.email, workspace_id=await self._personal_workspace_id(user.id),
                          actor_id=user.id, actor_email=user.email)
        return user

    def session_token(self, user: User) -> str:
        return self._security.jwt_manager().create_access_token(user.id, username=user.email)

    async def authenticate(self, credential: str) -> User:
        """A session JWT or a personal access token -> the active user."""
        if credential.startswith(self._security.TOKEN_PREFIX):
            token = await self._tokens.get_by_hash(self._security.hash_token(credential))
            if token is None or token.revoked:
                raise AuthenticationException("Invalid access token")
            token.last_used_at = utc_now_naive()
            await self._tokens.update(token)
            user_id = token.user_id
        else:
            try:
                user_id = self._security.jwt_manager().verify_token(credential, expected_type="access")["sub"]
            except Exception as exc:
                raise AuthenticationException("Session expired — sign in again") from exc
        user = await self._users.get_by_id(user_id)
        if user is None or not user.is_active:
            raise AuthenticationException("Account disabled")
        return user

    async def get_user(self, user_id: str) -> User | None:
        return await self._users.get_by_id(user_id)

    async def change_password(self, user: User, current: str, new: str) -> None:
        if not self._security.password_hasher.verify_password(current, user.password_hash):
            raise AuthenticationException("Current password is wrong")
        if len(new) < 8:
            raise BusinessException("Password must be at least 8 characters")
        user.password_hash = self._security.password_hasher.hash_password(new)
        await self._users.update(user)
        await self._audit("password_changed", user.email, workspace_id=await self._personal_workspace_id(user.id))
        await self._notify(user.id, "info", "Your password was changed", "If it wasn't you, contact your admin.", "#/account")

    # -- scope ------------------------------------------------------------------

    async def scope_for(self, user: User, workspace_id: str | None) -> Scope:
        """Resolve which workspace a request acts in (header X-Workspace, default personal)."""
        memberships = await self._memberships.for_user(user.id)
        if not memberships:  # repair: every user must have a personal workspace
            await self._create_personal_workspace(user, claim_legacy=False)
            memberships = await self._memberships.for_user(user.id)
        chosen = None
        if workspace_id:
            chosen = next((m for m in memberships if m.workspace_id == workspace_id), None)
            if chosen is None:
                raise AuthorizationException("You are not a member of that workspace")
        else:
            workspaces = {w.id: w for w in await self._workspaces.list_by_ids([m.workspace_id for m in memberships])}
            chosen = next((m for m in memberships if workspaces.get(m.workspace_id) and
                           workspaces[m.workspace_id].kind == KIND_PERSONAL), memberships[-1])
        return Scope(user_id=user.id, workspace_id=chosen.workspace_id, role=chosen.role,
                     is_admin=user.is_admin, email=user.email)

    # -- workspaces ---------------------------------------------------------------

    async def my_workspaces(self, user: User) -> list[dict]:
        memberships = await self._memberships.for_user(user.id)
        workspaces = {w.id: w for w in await self._workspaces.list_by_ids([m.workspace_id for m in memberships])}
        return [{"id": m.workspace_id, "name": workspaces[m.workspace_id].name, "kind": workspaces[m.workspace_id].kind,
                 "role": m.role} for m in sorted(memberships, key=lambda m: m.created_at) if m.workspace_id in workspaces]

    async def create_workspace(self, user: User, name: str) -> Workspace:
        if not name.strip():
            raise BusinessException("Workspace name is required")
        workspace = Workspace(id=str(uuid4()), name=name.strip()[:200], kind=KIND_TEAM, owner_id=user.id)
        await self._workspaces.add(workspace)
        await self._memberships.add(Membership(id=str(uuid4()), workspace_id=workspace.id, user_id=user.id, role=ROLE_OWNER))
        await self._audit("workspace_created", workspace.name, workspace_id=workspace.id)
        return workspace

    async def get_workspace(self, workspace_id: str) -> Workspace:
        workspace = await self._workspaces.get_by_id(workspace_id)
        if workspace is None:
            raise NotFoundException("Workspace not found")
        return workspace

    async def save_workspace(self, workspace: Workspace) -> Workspace:
        saved = await self._workspaces.update(workspace)
        await self._audit("workspace_renamed", workspace.name, workspace_id=workspace.id)
        return saved

    async def members(self, workspace_id: str) -> list[dict]:
        result = []
        for membership in await self._memberships.for_workspace(workspace_id):
            user = await self._users.get_by_id(membership.user_id)
            if user:
                result.append({"user_id": user.id, "email": user.email, "name": user.name, "role": membership.role})
        return result

    async def add_member(self, scope: Scope, email: str, role: str) -> dict:
        await self._require_team_owner(scope)
        if role not in ROLES:
            raise BusinessException(f"role must be one of {', '.join(ROLES)}")
        user = await self._users.get_by_email(email)
        if user is None:
            raise NotFoundException("No account with that email — ask an admin to create it first")
        existing = await self._memberships.get(scope.workspace_id, user.id)
        if existing:
            existing.role = role
            await self._memberships.update(existing)
        else:
            await self._memberships.add(Membership(id=str(uuid4()), workspace_id=scope.workspace_id, user_id=user.id, role=role))
        workspace = await self.get_workspace(scope.workspace_id)
        await self._audit("member_role_changed" if existing else "member_added", user.email, role=role)
        await self._notify(user.id, "info", f"You were {'given the ' + role + ' role in' if existing else 'added to'} "
                           f"“{workspace.name}”", f"By {scope.email} · role: {role}", "", workspace_id=workspace.id)
        return {"user_id": user.id, "email": user.email, "role": role}

    async def remove_member(self, scope: Scope, user_id: str) -> None:
        await self._require_team_owner(scope)
        membership = await self._memberships.get(scope.workspace_id, user_id)
        if membership is None:
            raise NotFoundException("Not a member")
        owners = [m for m in await self._memberships.for_workspace(scope.workspace_id) if m.role == ROLE_OWNER]
        if membership.role == ROLE_OWNER and len(owners) == 1:
            raise BusinessException("A workspace needs at least one owner")
        await self._memberships.delete(membership.id)
        removed = await self._users.get_by_id(user_id)
        workspace = await self.get_workspace(scope.workspace_id)
        await self._audit("member_removed", removed.email if removed else user_id, role=membership.role)
        await self._notify(user_id, "warning", f"You were removed from “{workspace.name}”", f"By {scope.email}")

    async def _require_team_owner(self, scope: Scope) -> None:
        if not scope.is_owner:
            raise AuthorizationException("Only workspace owners can manage members")
        if (await self.get_workspace(scope.workspace_id)).kind != KIND_TEAM:
            raise BusinessException("Personal workspaces can't be shared — create a team workspace")

    async def _create_personal_workspace(self, user: User, claim_legacy: bool) -> None:
        legacy = await self._workspaces.get_by_id(LEGACY_WORKSPACE_ID) if claim_legacy else None
        if legacy and not legacy.owner_id:
            legacy.owner_id = user.id
            await self._workspaces.update(legacy)
            await self._memberships.add(Membership(id=str(uuid4()), workspace_id=legacy.id, user_id=user.id, role=ROLE_OWNER))
            return  # the existing single-user data becomes this user's personal workspace
        workspace = Workspace(id=str(uuid4()), name="Personal", kind=KIND_PERSONAL, owner_id=user.id)
        await self._workspaces.add(workspace)
        await self._memberships.add(Membership(id=str(uuid4()), workspace_id=workspace.id, user_id=user.id, role=ROLE_OWNER))
        if self._on_workspace_created:
            await self._on_workspace_created(Scope(user_id=user.id, workspace_id=workspace.id, role=ROLE_OWNER))

    # -- access tokens ------------------------------------------------------------

    async def create_token(self, user: User, name: str) -> tuple[ApiToken, str]:
        plaintext, token_hash, prefix = self._security.new_access_token()
        token = ApiToken(id=str(uuid4()), user_id=user.id, name=(name or "token").strip()[:120],
                         token_hash=token_hash, prefix=prefix)
        await self._tokens.add(token)
        await self._audit("token_created", token.name, workspace_id=await self._personal_workspace_id(user.id),
                          prefix=token.prefix)
        await self._notify(user.id, "info", f"New access token “{token.name}” created",
                           "It can act as you from Claude Code, VS Code or a runner. Revoke it in Account if unexpected.",
                           "#/account")
        return token, plaintext

    async def list_tokens(self, user: User) -> list[ApiToken]:
        return [t for t in await self._tokens.for_user(user.id) if not t.revoked]

    async def revoke_token(self, user: User, token_id: str) -> None:
        token = await self._tokens.get_by_id(token_id)
        if token is None or token.user_id != user.id:
            raise NotFoundException("Token not found")
        token.revoked = True
        await self._tokens.update(token)
        await self._audit("token_revoked", token.name, workspace_id=await self._personal_workspace_id(user.id),
                          prefix=token.prefix)

    # -- admin ------------------------------------------------------------------

    async def list_users(self) -> list[User]:
        return await self._users.list_all()

    async def set_user_flags(self, user_id: str, is_active: bool | None, is_admin: bool | None) -> User:
        user = await self._users.get_by_id(user_id)
        if user is None:
            raise NotFoundException("User not found")
        if is_active is not None:
            user.is_active = is_active
        if is_admin is not None:
            user.is_admin = is_admin
        saved = await self._users.update(user)
        await self._audit("user_updated", user.email, workspace_id="", is_active=is_active, is_admin=is_admin)
        return saved
