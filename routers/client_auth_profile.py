import os
from uuid import uuid4
from ninja import Router, File, Form
from ninja.errors import HttpError
from ninja.files import UploadedFile
from django.contrib.auth.hashers import make_password, check_password
from django.shortcuts import get_object_or_404
from accounts.models import Client, ClientBankAccount, ClientGameAccount
from accounts.auth import client_auth, create_client_token    # 引入會員驗證器
from typing import Optional
from schemas import ClientRegisterInSchema, AddGameAccountInSchema, AddBankAccountInSchema, ClientLoginInSchema, ChangePasswordInSchema 


public_client_router = Router(tags=["前台-會員註冊與資料管理"])

client_profile_router = Router(tags=["前台會員-個人資料管理"], auth=client_auth)  # 使用會員驗證器

@public_client_router.post("/register", summary="會員註冊")
def register_client(request, payload: ClientRegisterInSchema):
    if Client.objects.filter(account=payload.account).exists():
        raise HttpError(400, "帳號已存在")
    if Client.objects.filter(phonenumber=payload.phonenumber).exists():
        raise HttpError(400, "手機號碼已存在")
    if Client.objects.filter(email=payload.email).exists():
        raise HttpError(400, "電子郵件已存在")
    if Client.objects.filter(id_code=payload.id_code).exists(): 
        raise HttpError(400, "身分證字號已存在")

    client = Client.objects.create(
        account=payload.account,
        password=make_password(payload.password),
        name=payload.name,
        id_code=payload.id_code,
        phonenumber=payload.phonenumber,
        email=payload.email,
            )

    return {"message": "註冊成功", "client_id": client.id, "account": client.account}

@public_client_router.post("/login", summary="會員登入")
def client_login(request, payload: ClientLoginInSchema):
    client = Client.objects.filter(account=payload.account).first()
    if not client or not check_password(payload.password, client.password):
        raise HttpError(401, "帳號或密碼錯誤")
    if not client.is_active:
        raise HttpError(403, "此帳號已被停用，請聯絡客服人員")

    token = create_client_token(client.id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "client": {
            "id": client.id,
            "account": client.account,
            "name": client.name,
            "id_verified": client.id_verified
        }
    }

@client_profile_router.put("/change-password")
def change_client_password(request, payload: ChangePasswordInSchema):
    client: Client = request.auth  # 直接取得目前登入的會員物件

    if not check_password(payload.old_password, client.password):
        raise HttpError(400, "舊密碼輸入錯誤")

    if len(payload.new_password) < 6:
        raise HttpError(400, "新密碼長度至少需 6 個字元")

    client.password = make_password(payload.new_password)
    client.save(update_fields=["password"])

    return {"status": "success", "message": "密碼修改成功"}

@client_profile_router.post("/upload-idcard", summary="上傳身分證照片")
def upload_idcard(request,  
                #   client_id: int,
                  idcard_front: Optional[UploadedFile] = File(None),
                  idcard_back: Optional[UploadedFile] = File(None)
                  ):
    
    client: Client = request.auth  # 直接取得目前登入的會員物件
    if not isinstance(client, Client):
        raise HttpError(403, "未授權的操作")

    # client = get_object_or_404(Client, id=client_id)
    upload_dir = os.path.join("media", "idcard")
    os.makedirs(upload_dir, exist_ok=True)

    if not idcard_front or not idcard_back:
        raise HttpError(400, "必須上傳身分證正反面照片")

    # 儲存前面照片
    if idcard_front:
        ext = idcard_front.name.split('.')[-1]
        fname = f"front_{uuid4().hex}.{ext}"
        fpath = os.path.join(upload_dir, fname)
        with open(fpath, "wb+") as dst:
            for chunk in idcard_front.chunks():
                dst.write(chunk)
        client.idcard_front_img = f"idcard/{fname}"

    # 儲存後面照片
    if idcard_back:
        ext = idcard_back.name.split('.')[-1]
        fname = f"back_{uuid4().hex}.{ext}"
        fpath = os.path.join(upload_dir, fname)
        with open(fpath, "wb+") as dst:
            for chunk in idcard_back.chunks():
                dst.write(chunk)
        client.idcard_back_img = f"idcard/{fname}"

    client.id_verified = False
    client.save()
    return {
        "status": "success",
        "message": "身分證照片上傳成功，請等待管理員審核"
    }

@client_profile_router.post("/game-accounts")
def add_game_account(request, payload: AddGameAccountInSchema):
    client: Client = request.auth  # 直接取得目前登入的會員物件
    if not isinstance(client, Client):
        raise HttpError(403, "未授權的操作")
    game_acc = ClientGameAccount.objects.create(
        client=client,
        game_name=payload.game_name,
        game_id=payload.game_id,
        character_name=payload.character_name
    )
    return {
        "id": game_acc.id,
        "game_name": game_acc.game_name,
        "game_id": game_acc.game_id,
        "character_name": game_acc.character_name
    }

@client_profile_router.post("/bank-accounts")
def add_bank_account(
    request,
    client_id: int,    bank_name: str = Form(...),
    account_number: str = Form(...),
    account_holder_name: str = Form(...),
    passbook_img: Optional[UploadedFile] = File(None)
):
    client: Client = request.auth  # 直接取得目前登入的會員物件
    if not isinstance(client, Client):
        raise HttpError(403, "未授權的操作")
    
    passbook_path = None

    if passbook_img:
        upload_dir = os.path.join("media", "passbook")
        os.makedirs(upload_dir, exist_ok=True)
        ext = passbook_img.name.split('.')[-1]
        fname = f"passbook_{uuid4().hex}.{ext}"
        fpath = os.path.join(upload_dir, fname)
        with open(fpath, "wb+") as dst:
            for chunk in passbook_img.chunks():
                dst.write(chunk)
        passbook_path = f"passbook/{fname}"

    bank_acc = ClientBankAccount.objects.create(
        client=client,
        bank_name=bank_name,
        account_number=account_number,
        account_holder_name=account_holder_name,
        passbook_img=passbook_path,
        is_verified=False
    )

    return {
        "id": bank_acc.id,
        "bank_name": bank_acc.bank_name,
        "account_number": bank_acc.account_number,
        "account_holder_name": bank_acc.account_holder_name,
        "is_verified": bank_acc.is_verified
    }