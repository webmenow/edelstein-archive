document.addEventListener('DOMContentLoaded', () => {
  const searchInput = document.getElementById('searchInput');
  const clearBtn = document.getElementById('clearBtn');
  const noResults = document.getElementById('noResults');
  if (!searchInput || !clearBtn || !noResults) return;

  const items = Array.from(document.querySelectorAll('.search-item'));

  // Упрощенный стеммер русского языка для выделения корня слова
  function russianStem(word) {
    word = word.toLowerCase().replace(/[^а-яё]/g, '');
    if (word.length <= 3) return word;
    const suffixes = [
      'ами', 'ями', 'ого', 'его', 'ому', 'ему', 'ыми', 'ими', 'ах', 'ях',
      'ом', 'ем', 'ой', 'ей', 'ий', 'ый', 'ая', 'яя', 'ое', 'ее', 'ые', 'ие',
      'ых', 'их', 'ую', 'юю', 'ов', 'ев', 'ам', 'ям', 'а', 'я', 'о', 'е',
      'ы', 'и', 'у', 'ю', 'ь', 'й', 'тся', 'ться'
    ];
    for (const s of suffixes) {
      if (word.endsWith(s) && word.length - s.length >= 3) {
        return word.slice(0, -s.length);
      }
    }
    return word;
  }

  // Подготовка поискового индекса при загрузке страницы
  const searchIndex = items.map(item => {
    const fullText = (item.textContent || '').toLowerCase();
    // Выделяем уникальные корни слов для быстрой проверки
    const words = fullText.split(/\s+/).map(w => russianStem(w)).filter(w => w.length > 2);
    return {
      element: item,
      rawText: fullText,
      stems: new Set(words)
    };
  });

  function filterItems() {
    const query = searchInput.value.toLowerCase().trim();

    if (query.length > 0) {
      clearBtn.classList.remove('hidden');
    } else {
      clearBtn.classList.add('hidden');
    }

    if (!query) {
      searchIndex.forEach(entry => entry.element.classList.remove('hidden'));
      noResults.classList.add('hidden');
      return;
    }

    const queryWords = query.split(/\s+/).filter(w => w.length > 0);
    const queryStems = queryWords.map(w => russianStem(w));

    let visibleCount = 0;

    searchIndex.forEach(entry => {
      // Проверяем, находятся ли корни искомых слов в тексте статьи
      const isMatch = queryStems.every(qStem => {
        // Ищем совпадение либо по точному вхождению подстроки, либо по корню
        if (entry.rawText.includes(qStem)) return true;
        for (const docStem of entry.stems) {
          if (docStem.includes(qStem) || qStem.includes(docStem)) {
            return true;
          }
        }
        return false;
      });

      if (isMatch) {
        entry.element.classList.remove('hidden');
        visibleCount++;
      } else {
        entry.element.classList.add('hidden');
      }
    });

    if (visibleCount === 0) {
      noResults.classList.remove('hidden');
    } else {
      noResults.classList.add('hidden');
    }
  }

  searchInput.addEventListener('input', filterItems);

  clearBtn.addEventListener('click', () => {
    searchInput.value = '';
    filterItems();
    searchInput.focus();
  });

  // Обработка параметров из URL (?q=...)
  const params = new URLSearchParams(window.location.search);
  const q = params.get('q');
  if (q) {
    searchInput.value = q;
    filterItems();
  }
});
