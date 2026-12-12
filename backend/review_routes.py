"""Staging-only controls. The authenticated user supplies the second signature."""
from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .monitor import resolve
from .release_gate import Attestation, Relation, seal, select_manifest


class Package(BaseModel):
    model_config = ConfigDict(extra='forbid')
    members: list[Attestation] = Field(min_length=1,max_length=150)
    links: list[Relation] = Field(max_length=1000)


class Selection(BaseModel):
    model_config = ConfigDict(extra='forbid')
    digest: str = Field(pattern='^[a-f0-9]{64}$')
    expected: str | None


class Resolution(BaseModel):
    model_config = ConfigDict(extra='forbid')
    notes: str = Field(min_length=12,max_length=1000)


def register(router, store, settings, allowed, reviewers):
    def reviewer(user=Depends(allowed)):
        if user.id not in reviewers:
            raise HTTPException(403,'Independent reviewer required.')
        return user.id

    def perform(action, actor, *args):
        try:
            with store.repository.pool.connection() as conn:
                return action(conn,settings,actor,*args)
        except PermissionError:
            raise HTTPException(403,'Independent reviewer required.') from None
        except ValueError as exc:
            raise HTTPException(409,str(exc)) from None

    @router.post('/packages/seal')
    def freeze(package:Package, actor=Depends(reviewer)):
        return {'digest':perform(seal,actor,package.members,package.links)}

    @router.post('/packages/select')
    def select(selection:Selection, actor=Depends(reviewer)):
        return {'digest':perform(select_manifest,actor,selection.digest,selection.expected)}

    @router.post('/snapshots/{ident}/resolve')
    def clear(ident:str, resolution:Resolution, actor=Depends(reviewer)):
        perform(resolve,actor,ident,resolution.notes)
        return {'status':'resolved'}
