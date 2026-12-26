from sqlalchemy import Column, Integer, String, Float, Text, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from database import Base


class Stable(Base):
    __tablename__ = "stables"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    address = Column(String)
    lat = Column(Float)
    lon = Column(Float)

    # Цены
    price_board = Column(Integer, default=0)
    price_training = Column(Integer, default=0)

    # Текстовые данные
    discipline = Column(String)
    description = Column(Text)
    contact = Column(String)

    # Ссылка на сайт и картинка
    website_url = Column(String, default="")
    image_url = Column(String, default="")

    # Инфраструктура (True/False)
    has_warm_wash = Column(Boolean, default=False)
    has_summer_wash = Column(Boolean, default=False)
    has_summer_stables = Column(Boolean, default=False)
    has_solarium = Column(Boolean, default=False)
    has_indoor_arena = Column(Boolean, default=False)
    has_levalds = Column(Boolean, default=False)
    has_vet = Column(Boolean, default=False)

    # Связь с отзывами
    reviews = relationship("Review", back_populates="stable")


class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    stable_id = Column(Integer, ForeignKey("stables.id"))
    author = Column(String, nullable=False)
    text = Column(Text, nullable=False)
    rating = Column(Integer, default=5)

    # Связь с конюшней
    stable = relationship("Stable", back_populates="reviews")