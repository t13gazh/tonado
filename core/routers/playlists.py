"""Playlist API routes."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from core.dependencies import (
    get_auth_service,
    get_playback_dispatcher,
    get_player,
    get_playlist_service,
    require_tier,
)
from core.playback_dispatcher import PlaybackDispatcher
from core.services.auth_service import AuthService, AuthTier
from core.schemas.common import ContentType
from core.services.player_service import PlayerService
from core.services.playlist_service import DuplicatePlaylistName, PlaylistService

_DUPLICATE_NAME_MSG = "Diese Playlist gibt es schon"

router = APIRouter(prefix="/api/playlists", tags=["playlists"])


@router.get("/")
async def list_playlists(svc: PlaylistService = Depends(get_playlist_service)) -> list[dict]:
    playlists = await svc.list_playlists()
    return [p.to_summary() for p in playlists]


@router.get("/{playlist_id}")
async def get_playlist(playlist_id: int, svc: PlaylistService = Depends(get_playlist_service)) -> dict:
    p = await svc.get_playlist(playlist_id)
    if p is None:
        raise HTTPException(404, "Playlist not found")
    return p.to_dict()


class CreatePlaylistRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)


@router.post("/", status_code=201)
async def create_playlist(
    req: CreatePlaylistRequest,
    request: Request,
    svc: PlaylistService = Depends(get_playlist_service),
    auth: AuthService = Depends(get_auth_service),
) -> dict:
    require_tier(request, AuthTier.PARENT, auth)
    name = req.name.strip()
    if not name:
        raise HTTPException(400, "Bitte gib einen Namen ein.")
    try:
        p = await svc.create_playlist(name)
    except DuplicatePlaylistName:
        raise HTTPException(409, _DUPLICATE_NAME_MSG)
    return p.to_summary()


class RenamePlaylistRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)


@router.put("/{playlist_id}")
async def rename_playlist(
    playlist_id: int,
    req: RenamePlaylistRequest,
    request: Request,
    svc: PlaylistService = Depends(get_playlist_service),
    auth: AuthService = Depends(get_auth_service),
) -> dict:
    require_tier(request, AuthTier.PARENT, auth)
    new_name = req.name.strip()
    if not new_name:
        raise HTTPException(400, "Bitte gib einen Namen ein.")
    try:
        renamed = await svc.rename_playlist(playlist_id, new_name)
    except DuplicatePlaylistName:
        raise HTTPException(409, _DUPLICATE_NAME_MSG)
    if not renamed:
        raise HTTPException(404, "Playlist not found")
    p = await svc.get_playlist(playlist_id)
    if p is None:
        raise HTTPException(404, "Playlist not found")
    return p.to_summary()


@router.delete("/{playlist_id}")
async def delete_playlist(
    playlist_id: int,
    request: Request,
    svc: PlaylistService = Depends(get_playlist_service),
    auth: AuthService = Depends(get_auth_service),
) -> dict:
    require_tier(request, AuthTier.PARENT, auth)
    if not await svc.delete_playlist(playlist_id):
        raise HTTPException(404, "Playlist not found")
    return {"status": "ok"}


class AddItemRequest(BaseModel):
    content_type: ContentType
    content_path: str = Field(min_length=1)
    title: str | None = None


@router.post("/{playlist_id}/items", status_code=201)
async def add_item(
    playlist_id: int,
    req: AddItemRequest,
    request: Request,
    svc: PlaylistService = Depends(get_playlist_service),
    auth: AuthService = Depends(get_auth_service),
) -> dict:
    require_tier(request, AuthTier.PARENT, auth)
    item = await svc.add_item(
        playlist_id, req.content_type, req.content_path, req.title,
    )
    if item is None:
        raise HTTPException(404, "Playlist not found")
    return item.to_dict()


@router.delete("/items/{item_id}")
async def remove_item(
    item_id: int,
    request: Request,
    svc: PlaylistService = Depends(get_playlist_service),
    auth: AuthService = Depends(get_auth_service),
) -> dict:
    require_tier(request, AuthTier.PARENT, auth)
    if not await svc.remove_item(item_id):
        raise HTTPException(404, "Item not found")
    return {"status": "ok"}


@router.post("/{playlist_id}/play")
async def play_playlist(
    playlist_id: int,
    svc: PlaylistService = Depends(get_playlist_service),
    player: PlayerService = Depends(get_player),
    dispatcher: PlaybackDispatcher | None = Depends(get_playback_dispatcher),
) -> dict:
    """Play all items in a playlist sequentially."""
    p = await svc.get_playlist(playlist_id)
    if p is None:
        raise HTTPException(404, "Playlist not found")
    if not p.items:
        raise HTTPException(400, "Diese Liste ist noch leer.")

    # Collect all content paths and play as queue
    paths = [item.content_path for item in p.items]
    single_folder = len(paths) == 1 and p.items[0].content_type == "folder"
    if single_folder:
        await player.play_folder(paths[0])
    else:
        await player.play_urls(paths)

    if dispatcher is not None:
        if single_folder:
            # A one-item folder playlist behaves exactly like a folder play,
            # so expose it as such — rename_folder blocks consistently.
            dispatcher.set_source(ContentType.FOLDER, paths[0])
        else:
            dispatcher.set_source(
                ContentType.PLAYLIST,
                f"playlist:{playlist_id}",
                source_id=playlist_id,
            )

    return {"status": "ok", "items": len(p.items)}
