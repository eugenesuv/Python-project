from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_active_user
from app.schemas.review import ReviewCreate, ReviewResponse
from app.models.user import User
from app.services.review_service import ReviewService
from app.core.file_validation import FileValidationError

router = APIRouter()


@router.post("/", response_model=ReviewResponse, status_code=201)
async def create_review(
    review_data: ReviewCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Создать отзыв"""
    service = ReviewService(db)
    review = await service.create_review(review_data, current_user.id)
    
    # Автоматическая модерация
    await service.moderate_review(review.id)
    
    return review


@router.get("/place/{place_id}", response_model=List[ReviewResponse])
async def get_place_reviews(
    place_id: int,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db)
):
    """Получить отзывы для места"""
    service = ReviewService(db)
    reviews = await service.get_place_reviews(place_id, limit, offset)
    return reviews


@router.get("/{review_id}", response_model=ReviewResponse)
async def get_review(
    review_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Получить отзыв по ID (для модерации)"""
    service = ReviewService(db)
    review = await service.get_review(review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return review


@router.post("/{review_id}/report")
async def report_review(
    review_id: int,
    reason: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Пожаловаться на отзыв"""
    service = ReviewService(db)
    await service.report_review(review_id, current_user.id, reason)
    return {"message": "Report submitted"}


@router.post("/upload", status_code=201)
async def upload_review_photo(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Загрузить фото для отзыва
    
    Принимает файл в формате multipart/form-data
    Возвращает URL загруженного файла
    """
    service = ReviewService(db)
    
    try:
        # Читаем содержимое файла
        file_content = await file.read()
        
        # Загружаем файл
        file_url = await service.upload_review_photo(
            file_content=file_content,
            filename=file.filename or "image.jpg",
            user_id=current_user.id
        )
        
        return JSONResponse(
            status_code=201,
            content={"url": file_url, "filename": file.filename}
        )
    except FileValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при загрузке файла: {str(e)}")

