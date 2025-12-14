#!/usr/bin/env python
"""Скрипт для запуска тестов полнотекстового поиска"""
import sys
import os

# Добавляем /app в PYTHONPATH
sys.path.insert(0, '/app')

# Теперь запускаем pytest
import pytest

if __name__ == '__main__':
    # Запускаем тесты полнотекстового поиска
    exit_code = pytest.main([
        'tests/test_place_service.py::test_prepare_tsquery',
        'tests/test_place_service.py::test_fulltext_search_russian_query',
        'tests/test_place_service.py::test_fulltext_search_partial_match',
        'tests/test_place_service.py::test_fulltext_search_hybrid_approach',
        'tests/test_place_service.py::test_fulltext_search_performance',
        '-v'
    ])
    sys.exit(exit_code)




