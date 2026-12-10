"""Presentation labels only. ML genre codes and saved features remain unchanged."""
GENRES = {
    'Action': 'Экшн', 'Adventure': 'Шытырман оқиға', 'Animation': 'Анимация',
    'Children': 'Балаларға арналған', 'Comedy': 'Комедия', 'Crime': 'Қылмыс',
    'Documentary': 'Деректі фильм', 'Drama': 'Драма', 'Fantasy': 'Фэнтези',
    'Film-Noir': 'Нуар', 'Horror': 'Қорқынышты фильм', 'Musical': 'Мюзикл',
    'Mystery': 'Детектив', 'Romance': 'Мелодрама', 'Sci-Fi': 'Ғылыми фантастика',
    'Thriller': 'Триллер', 'War': 'Соғыс', 'Western': 'Вестерн',
    '(no genres listed)': 'Жанры көрсетілмеген', 'IMAX': 'IMAX',
}


def genre_list(genres):
    return ', '.join(GENRES.get(genre, genre) for genre in genres)
