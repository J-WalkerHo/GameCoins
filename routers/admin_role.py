from ninja import Router, Schema
from ninja.errors import HttpError
from django.shortcuts import get_object_or_404
from django.contrib.auth.hashers import make_password
from typing import List, Optional, Dict, Any

from accounts.models import CustomAdminUser
from routers.admin_auth import admin_auth
from schemas import CustomAdminUserOutSchema, CreateCustomAdminUserInSchema, UpdateCustomAdminUserInSchema

router = Router(tags=["後台-系統管理員與權限控制"], auth=admin_auth)


def serialize_admin_user(u: CustomAdminUser) -> dict:
    return {
        "id": u.id,
        "username": u.username,
        "name": u.name,
        "is_active": u.is_active,
        "is_super_admin": u.is_super_admin,
        "permissions": u.permissions or {},
        "last_login": u.last_login.strftime("%Y-%m-%d %H:%M:%S") if u.last_login else None,
        "date_joined": u.created_at.strftime("%Y-%m-%d %H:%M:%S") if u.created_at else "",
    }

@router.get("/admin-users", response=List[CustomAdminUserOutSchema], summary="取得所有管理員帳號清單")
def list_admin_users(request):
    admin_users = CustomAdminUser.objects.all().order_by('-id')
    return [serialize_admin_user(u) for u in admin_users]

@router.post("/admin-users", response=CustomAdminUserOutSchema, summary="建立新的管理員帳號")
def create_admin_user(request, payload: CreateCustomAdminUserInSchema):
    if CustomAdminUser.objects.filter(username=payload.username).exists():
        raise HttpError(400, "管理員帳號已存在，請使用其他帳號名稱")

    default_permissions = payload.permissions if payload.permissions is not None else {
        "products": True,
        "members": True,
        "orders": True,
        "cashflow": False,
        "system": False
        }
    new_user = CustomAdminUser.objects.create(
        username=payload.username,
        name=payload.name,
        password=make_password(payload.password),
        is_active=payload.is_active,
        is_super_admin=payload.is_super_admin,
        permissions=payload.permissions or {}
    )
    return serialize_admin_user(new_user)

@router.put("/admin-users/{user_id}", response=CustomAdminUserOutSchema, summary="更新管理員帳號資訊")
def update_admin_user(request, user_id: int, payload: UpdateCustomAdminUserInSchema):
    user = get_object_or_404(CustomAdminUser, id=user_id)

    if payload.name is not None:
        user.name = payload.name
    if payload.password is not None:
        user.password = make_password(payload.password)
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.is_super_admin is not None:
        user.is_super_admin = payload.is_super_admin
    if payload.permissions is not None:
        user.permissions = payload.permissions

    user.save()
    return serialize_admin_user(user)

@router.delete("/admin-users/{user_id}")
def delete_admin_user(request, user_id: int):
    user = get_object_or_404(CustomAdminUser, id=user_id)
    if user.is_super_admin:
        from ninja.errors import HttpError
        raise HttpError(400, "無法刪除超級管理員帳號")
    user.delete()
    return {"status": "success", "message": "管理員帳號已成功刪除"}