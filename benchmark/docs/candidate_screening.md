# Кандидаты на замену пертурбаций

Скрининг выполнен `pilot/benchmark/mbpp/screen_candidates.py` **без запуска модели**:
он измеряет сложность задач по их материалу (структура кода, поведение тестов), а не по
ответам Qwen3-8B. Модельный прогон — отдельный шаг.

Заменяемые слоты (см. `pilot/benchmark/design.json`): **1 × identify_bug** (условие
`static`, сейчас T05) и **3 × select_impl** (все условия, сейчас T13, T16, T18).

Отобранный шортлист с готовыми правками для `TASKS_DESIGN` — в
[`candidate_shortlist.md`](candidate_shortlist.md); этот файл генерируется скриптом
и содержит механический рейтинг всего пула.

## Как читать метрики

- `strict` — сгенерированные дистракторы, которые **валят видимые тесты**. Нужно ≥3, чтобы
  собрать `select_impl`-задачу по правилу `build_tasks.py` «ровно один проходящий кандидат».
- `ambiguous` — дистракторы, которые проходят видимые тесты, но валят скрытые
  (`challenge_test_list`). Именно они делают выбор реализации задачей на рассуждение,
  а не на сопоставление с тестами: по ним модель с наибольшей вероятностью ошибётся.
- `misattributed` — мутации, при которых падение происходит **не на изменённой строке**.
  Для `identify_bug` это шанс получить подлинную ошибку: модель указывает на строку,
  где проявился симптом, а не где дефект.
- `score` — структурная сложность (строки, ветвления, циклы, рекурсия, вложенность).

## Пул

Просмотрено задач: 459 (годных по минимальной сложности).

## select_impl: готовые к авторингу кандидаты

| MBPP id | accept | tests | score | strict | ambiguous | misattributed | Задача |
|---|---|---|---|---|---|---|---|
| 20 | — | 3 | 25 | 5 | 2 | 0 | Write a function to check if the given number is woodball or not. |
| 315 | — | 3 | 45 | 6 | 0 | 0 | Write a python function to find the first maximum length of even word. |
| 938 | — | 3 | 42 | 3 | 0 | 0 | Write a function to find three closest elements from three sorted arrays. |
| 423 | — | 3 | 41 | 5 | 0 | 0 | Write a function to solve gold mine problem. |
| 189 | — | 3 | 39 | 3 | 0 | 0 | Write a python function to find the first missing positive number. |
| 306 | — | 3 | 39 | 3 | 0 | 0 | Write a function to find the maximum sum of increasing subsequence from prefix till ith in |
| 342 | — | 3 | 39 | 4 | 0 | 0 | Write a function to find the smallest range that includes at-least one element from each o |
| 522 | — | 3 | 39 | 4 | 0 | 0 | Write a function to find the longest bitonic subsequence for the given array. |
| 622 | — | 3 | 39 | 6 | 0 | 0 | Write a function to find the median of two sorted arrays of same size. |
| 597 | — | 3 | 38 | 4 | 0 | 2 | Write a function to find kth element from the given two sorted arrays. |
| 453 | — | 3 | 37 | 5 | 0 | 0 | Write a python function to find the sum of even factors of a number. |
| 747 | — | 3 | 37 | 4 | 0 | 0 | Write a function to find the longest common subsequence for the given three string sequenc |
| 469 | — | 3 | 36 | 4 | 0 | 1 | Write a function to find the maximum profit earned from a maximum of k stock transactions |
| 714 | — | 3 | 35 | 5 | 0 | 0 | Write a python function to count the number of distinct power of prime factor of given num |
| 783 | — | 3 | 35 | 3 | 0 | 0 | Write a function to convert rgb color to hsv color. |
| 247 | — | 3 | 34 | 3 | 0 | 0 | Write a function to find the longest palindromic subsequence in the given string. |
| 516 | — | 3 | 34 | 5 | 0 | 2 | Write a function to sort a list of elements using radix sort. |
| 685 | — | 3 | 34 | 3 | 0 | 0 | Write a python function to find sum of prime numbers between 1 to n. |
| 107 | — | 3 | 33 | 4 | 0 | 0 | Write a python function to count hexadecimal numbers for a given range. |
| 853 | — | 3 | 33 | 4 | 0 | 0 | Write a python function to find sum of odd factors of a number. |

`accept` — id уже принят в `review_state.json` (не требует повторного просмотра),
`tests` — сколько видимых тестов даёт MBPP. Их часто мало: `T18` пришлось дополнять
собственными `tests` в `TASKS_DESIGN`, иначе слабый набор тестов не отличает один
кандидат от другого.

## identify_bug: кандидаты с риском неверной атрибуции строки

| MBPP id | accept | tests | score | strict | misattributed | Задача |
|---|---|---|---|---|---|---|
| 54 | — | 3 | 30 | 3 | 3 | Write a function to sort the given array by using counting sort. |
| 506 | — | 3 | 27 | 6 | 3 | Write a function to calculate the permutation coefficient of given p(n, k). |
| 844 | — | 3 | 22 | 6 | 3 | Write a python function to find the kth element in an array containing odd elements first  |
| 597 | — | 3 | 38 | 4 | 2 | Write a function to find kth element from the given two sorted arrays. |
| 516 | — | 3 | 34 | 5 | 2 | Write a function to sort a list of elements using radix sort. |
| 122 | — | 3 | 32 | 6 | 2 | Write a function to find n’th smart number. |
| 510 | — | 3 | 22 | 5 | 2 | Write a function to find the number of subsequences having product smaller than k for the  |
| 505 | — | 3 | 19 | 3 | 2 | Write a function to move all zeroes to the end of the given array. |
| 849 | — | 3 | 19 | 3 | 2 | Write a python function to find sum of all prime divisors of a given number. |
| 385 | — | 3 | 17 | 6 | 2 | Write a function to find the n'th perrin number using recursion. |
| 392 | — | 3 | 16 | 7 | 2 | Write a function to find the maximum sum possible by using the given equation f(n) = max(  |
| 389 | — | 3 | 13 | 6 | 2 | Write a function to find the n'th lucas number. |
| 245 | — | 3 | 38 | 2 | 1 | Write a function to find the maximum sum of bi-tonic sub-sequence for the given array. |
| 469 | — | 3 | 36 | 4 | 1 | Write a function to find the maximum profit earned from a maximum of k stock transactions |
| 179 | — | 3 | 31 | 4 | 1 | Write a function to find if the given number is a keith number or not. |
| 603 | — | 3 | 26 | 4 | 1 | Write a function to get a lucid number smaller than or equal to n. |
| 974 | — | 3 | 21 | 4 | 1 | Write a function to find the minimum total path sum in the given triangle. |
| 952 | — | 3 | 19 | 4 | 1 | Write a function to compute the value of ncr mod p. |
| 627 | — | 3 | 18 | 2 | 1 | Write a python function to find the smallest missing number from the given array. |
| 687 | — | 3 | 18 | 5 | 1 | Write a function to find the greatest common divisor (gcd) of two integers by using recurs |

## Детали верхних кандидатов

Ниже — код задачи и сгенерированные правки. `failbase` — дистрактор валит видимые
тесты (годится как вариант для `select_impl` и как затравка бага), `PASSbase` — не
валит (для задачи-заменителя не годится, но показателен: тесты слишком слабые).
`tb` — строка, где реально падает тест: если она отличается от `L`, симптом виден не
там же, где дефект.

### MBPP 20 — select_impl

Write a function to check if the given number is woodball or not.

```python
def is_woodall(x): 
	if (x % 2 == 0): 
		return False
	if (x == 1): 
		return True
	x = x + 1 
	p = 0
	while (x % 2 == 0): 
		x = x/2
		p = p + 1
		if (p == x): 
			return True
	return False
```

- `off_by_one` L7 tb=None — failbase/failchal
  - было: `p = 0`
  - стало: `p = 1`
- `off_by_one` L2 tb=None — failbase/failchal
  - было: `if (x % 2 == 0):`
  - стало: `if (x % 2 == 1):`
- `off_by_one` L4 tb=None — PASSbase/PASSchal
  - было: `if (x == 1):`
  - стало: `if (x == 2):`
- `off_by_one` L6 tb=None — failbase/failchal
  - было: `x = x + 1`
  - стало: `x = x + 2`
- `off_by_one` L8 tb=None — failbase/failchal
  - было: `while (x % 2 == 0):`
  - стало: `while (x % 2 == 1):`
- `off_by_one` L2 tb=None — PASSbase/failchal
  - было: `if (x % 2 == 0):`
  - стало: `if (x % 3 == 0):`
- `off_by_one` L8 tb=None — PASSbase/failchal
  - было: `while (x % 2 == 0):`
  - стало: `while (x % 3 == 0):`
- `off_by_one` L10 tb=None — failbase/failchal
  - было: `p = p + 1`
  - стало: `p = p + 2`

### MBPP 315 — select_impl

Write a python function to find the first maximum length of even word.

```python
def find_Max_Len_Even(str): 
    n = len(str) 
    i = 0
    currlen = 0
    maxlen = 0
    st = -1
    while (i < n): 
        if (str[i] == ' '): 
            if (currlen % 2 == 0): 
                if (maxlen < currlen): 
                    maxlen = currlen 
                    st = i - currlen 
            currlen = 0 
        else : 
            currlen += 1
        i += 1
    if (currlen % 2 == 0): 
        if (maxlen < currlen): 
            maxlen = currlen 
            st = i - currlen 
    if (st == -1): 
        return "-1" 
    return str[st: st + maxlen]
```

- `off_by_one` L3 tb=None — failbase/PASSchal
  - было: `i = 0`
  - стало: `i = 1`
- `off_by_one` L4 tb=None — failbase/PASSchal
  - было: `currlen = 0`
  - стало: `currlen = 1`
- `off_by_one` L5 tb=None — PASSbase/PASSchal
  - было: `maxlen = 0`
  - стало: `maxlen = 1`
- `off_by_one` L16 tb=None — failbase/PASSchal
  - было: `i += 1`
  - стало: `i += 2`
- `off_by_one` L17 tb=None — failbase/PASSchal
  - было: `if (currlen % 2 == 0):`
  - стало: `if (currlen % 2 == 1):`
- `off_by_one` L13 tb=None — failbase/PASSchal
  - было: `currlen = 0`
  - стало: `currlen = 1`
- `off_by_one` L15 tb=None — failbase/PASSchal
  - было: `currlen += 1`
  - стало: `currlen += 2`

### MBPP 938 — select_impl

Write a function to find three closest elements from three sorted arrays.

```python
import sys 

def find_closet(A, B, C, p, q, r): 
	diff = sys.maxsize 
	res_i = 0
	res_j = 0
	res_k = 0
	i = 0
	j = 0
	k = 0
	while(i < p and j < q and k < r): 
		minimum = min(A[i], min(B[j], C[k])) 
		maximum = max(A[i], max(B[j], C[k])); 
		if maximum-minimum < diff: 
			res_i = i 
			res_j = j 
			res_k = k 
			diff = maximum - minimum; 
		if diff == 0: 
			break
		if A[i] == minimum: 
			i = i+1
		elif B[j] == minimum: 
			j = j+1
		else: 
			k = k+1
	return A[res_i],B[res_j],C[res_k]
```

- `off_by_one` L5 tb=None — PASSbase/PASSchal
  - было: `res_i = 0`
  - стало: `res_i = 1`
- `off_by_one` L6 tb=None — PASSbase/PASSchal
  - было: `res_j = 0`
  - стало: `res_j = 1`
- `off_by_one` L7 tb=None — PASSbase/PASSchal
  - было: `res_k = 0`
  - стало: `res_k = 1`
- `off_by_one` L8 tb=None — PASSbase/PASSchal
  - было: `i = 0`
  - стало: `i = 1`
- `off_by_one` L9 tb=None — PASSbase/PASSchal
  - было: `j = 0`
  - стало: `j = 1`
- `off_by_one` L10 tb=None — failbase/PASSchal
  - было: `k = 0`
  - стало: `k = 1`
- `function` L12 tb=None — failbase/PASSchal
  - было: `minimum = min(A[i], min(B[j], C[k]))`
  - стало: `minimum = max(A[i], min(B[j], C[k]))`
- `function` L13 tb=None — failbase/PASSchal
  - было: `maximum = max(A[i], max(B[j], C[k]));`
  - стало: `maximum = min(A[i], max(B[j], C[k]));`

### MBPP 423 — select_impl

Write a function to solve gold mine problem.

```python
def get_maxgold(gold, m, n): 
    goldTable = [[0 for i in range(n)] 
                        for j in range(m)]   
    for col in range(n-1, -1, -1): 
        for row in range(m):  
            if (col == n-1): 
                right = 0
            else: 
                right = goldTable[row][col+1] 
            if (row == 0 or col == n-1): 
                right_up = 0
            else: 
                right_up = goldTable[row-1][col+1] 
            if (row == m-1 or col == n-1): 
                right_down = 0
            else: 
                right_down = goldTable[row+1][col+1] 
            goldTable[row][col] = gold[row][col] + max(right, right_up, right_down) 
    res = goldTable[0][0] 
    for i in range(1, m): 
        res = max(res, goldTable[i][0])  
    return res
```

- `function` L21 tb=None — failbase/PASSchal
  - было: `res = max(res, goldTable[i][0])`
  - стало: `res = min(res, goldTable[i][0])`
- `off_by_one` L7 tb=None — failbase/PASSchal
  - было: `right = 0`
  - стало: `right = 1`
- `off_by_one` L11 tb=None — failbase/PASSchal
  - было: `right_up = 0`
  - стало: `right_up = 1`
- `off_by_one` L15 tb=None — failbase/PASSchal
  - было: `right_down = 0`
  - стало: `right_down = 1`
- `function` L18 tb=None — failbase/PASSchal
  - было: `goldTable[row][col] = gold[row][col] + max(right, right_up, right_down)`
  - стало: `goldTable[row][col] = gold[row][col] + min(right, right_up, right_down)`

### MBPP 189 — select_impl

Write a python function to find the first missing positive number.

```python
def first_Missing_Positive(arr,n): 
    ptr = 0
    for i in range(n):
        if arr[i] == 1:
            ptr = 1
            break
    if ptr == 0:
        return(1)
    for i in range(n):
        if arr[i] <= 0 or arr[i] > n:
            arr[i] = 1
    for i in range(n):
        arr[(arr[i] - 1) % n] += n
    for i in range(n):
        if arr[i] <= n:
            return(i + 1)
    return(n + 1)
```

- `off_by_one` L2 tb=None — PASSbase/PASSchal
  - было: `ptr = 0`
  - стало: `ptr = 1`
- `off_by_one` L7 tb=None — failbase/PASSchal
  - было: `if ptr == 0:`
  - стало: `if ptr == 1:`
- `off_by_one` L17 tb=None — PASSbase/PASSchal
  - было: `return(n + 1)`
  - стало: `return(n + 2)`
- `off_by_one` L4 tb=None — failbase/PASSchal
  - было: `if arr[i] == 1:`
  - стало: `if arr[i] == 2:`
- `off_by_one` L5 tb=None — PASSbase/PASSchal
  - было: `ptr = 1`
  - стало: `ptr = 2`
- `off_by_one` L11 tb=None — failbase/PASSchal
  - было: `arr[i] = 1`
  - стало: `arr[i] = 2`

### MBPP 306 — select_impl

Write a function to find the maximum sum of increasing subsequence from prefix till ith in

```python
def max_sum_increasing_subseq(a, n, index, k):
	dp = [[0 for i in range(n)] 
			for i in range(n)]
	for i in range(n):
		if a[i] > a[0]:
			dp[0][i] = a[i] + a[0]
		else:
			dp[0][i] = a[i]
	for i in range(1, n):
		for j in range(n):
			if a[j] > a[i] and j > i:
				if dp[i - 1][i] + a[j] > dp[i - 1][j]:
					dp[i][j] = dp[i - 1][i] + a[j]
				else:
					dp[i][j] = dp[i - 1][j]
			else:
				dp[i][j] = dp[i - 1][j]
	return dp[index][k]
```

- `off_by_one` L17 tb=None — failbase/PASSchal
  - было: `dp[i][j] = dp[i - 1][j]`
  - стало: `dp[i][j] = dp[i - 2][j]`
- `off_by_one` L12 tb=None — failbase/PASSchal
  - было: `if dp[i - 1][i] + a[j] > dp[i - 1][j]:`
  - стало: `if dp[i - 2][i] + a[j] > dp[i - 1][j]:`
- `off_by_one` L15 tb=None — PASSbase/PASSchal
  - было: `dp[i][j] = dp[i - 1][j]`
  - стало: `dp[i][j] = dp[i - 2][j]`
- `off_by_one` L13 tb=None — failbase/PASSchal
  - было: `dp[i][j] = dp[i - 1][i] + a[j]`
  - стало: `dp[i][j] = dp[i - 2][i] + a[j]`

### MBPP 54 — identify_bug

Write a function to sort the given array by using counting sort.

```python
def counting_sort(my_list):
    max_value = 0
    for i in range(len(my_list)):
        if my_list[i] > max_value:
            max_value = my_list[i]
    buckets = [0] * (max_value + 1)
    for i in my_list:
        buckets[i] += 1
    i = 0
    for j in range(max_value + 1):
         for a in range(buckets[j]):
             my_list[i] = j
             i += 1
    return my_list
```

- `off_by_one` L2 tb=None — PASSbase/PASSchal
  - было: `max_value = 0`
  - стало: `max_value = 1`
- `off_by_one` L9 tb=12 — failbase/PASSchal
  - было: `i = 0`
  - стало: `i = 1`
- `off_by_one` L8 tb=12 — failbase/PASSchal
  - было: `buckets[i] += 1`
  - стало: `buckets[i] += 2`
- `off_by_one` L6 tb=None — PASSbase/PASSchal
  - было: `buckets = [0] * (max_value + 1)`
  - стало: `buckets = [0] * (max_value + 2)`
- `off_by_one` L10 tb=11 — failbase/PASSchal
  - было: `for j in range(max_value + 1):`
  - стало: `for j in range(max_value + 2):`

### MBPP 506 — identify_bug

Write a function to calculate the permutation coefficient of given p(n, k).

```python
def permutation_coefficient(n, k): 
	P = [[0 for i in range(k + 1)] 
			for j in range(n + 1)] 
	for i in range(n + 1): 
		for j in range(min(i, k) + 1): 
			if (j == 0): 
				P[i][j] = 1
			else: 
				P[i][j] = P[i - 1][j] + ( 
						j * P[i - 1][j - 1]) 
			if (j < k): 
				P[i][j + 1] = 0
	return P[n][k]
```

- `off_by_one` L4 tb=7 — failbase/PASSchal
  - было: `for i in range(n + 1):`
  - стало: `for i in range(n + 2):`
- `function` L5 tb=9 — failbase/PASSchal
  - было: `for j in range(min(i, k) + 1):`
  - стало: `for j in range(max(i, k) + 1):`
- `off_by_one` L5 tb=9 — failbase/PASSchal
  - было: `for j in range(min(i, k) + 1):`
  - стало: `for j in range(min(i, k) + 2):`
- `off_by_one` L6 tb=None — failbase/PASSchal
  - было: `if (j == 0):`
  - стало: `if (j == 1):`
- `off_by_one` L7 tb=None — failbase/PASSchal
  - было: `P[i][j] = 1`
  - стало: `P[i][j] = 2`
- `off_by_one` L12 tb=None — failbase/PASSchal
  - было: `P[i][j + 1] = 0`
  - стало: `P[i][j + 1] = 1`
- `off_by_one` L3 tb=None — PASSbase/PASSchal
  - было: `for j in range(n + 1)]`
  - стало: `for j in range(n + 2)]`
- `off_by_one` L2 tb=None — PASSbase/PASSchal
  - было: `P = [[0 for i in range(k + 1)]`
  - стало: `P = [[0 for i in range(k + 2)]`

### MBPP 844 — identify_bug

Write a python function to find the kth element in an array containing odd elements first 

```python
def get_Number(n, k): 
    arr = [0] * n; 
    i = 0; 
    odd = 1; 
    while (odd <= n):   
        arr[i] = odd; 
        i += 1; 
        odd += 2;
    even = 2; 
    while (even <= n): 
        arr[i] = even; 
        i += 1;
        even += 2; 
    return arr[k - 1];
```

- `off_by_one` L3 tb=11 — failbase/PASSchal
  - было: `i = 0;`
  - стало: `i = 1;`
- `off_by_one` L4 tb=None — failbase/PASSchal
  - было: `odd = 1;`
  - стало: `odd = 2;`
- `off_by_one` L9 tb=None — failbase/PASSchal
  - было: `even = 2;`
  - стало: `even = 3;`
- `off_by_one` L7 tb=11 — failbase/PASSchal
  - было: `i += 1;`
  - стало: `i += 2;`
- `off_by_one` L8 tb=None — failbase/PASSchal
  - было: `odd += 2;`
  - стало: `odd += 3;`
- `off_by_one` L12 tb=11 — failbase/PASSchal
  - было: `i += 1;`
  - стало: `i += 2;`
- `off_by_one` L13 tb=None — PASSbase/PASSchal
  - было: `even += 2;`
  - стало: `even += 3;`

### MBPP 597 — identify_bug

Write a function to find kth element from the given two sorted arrays.

```python
def find_kth(arr1, arr2, m, n, k):
	sorted1 = [0] * (m + n)
	i = 0
	j = 0
	d = 0
	while (i < m and j < n):
		if (arr1[i] < arr2[j]):
			sorted1[d] = arr1[i]
			i += 1
		else:
			sorted1[d] = arr2[j]
			j += 1
		d += 1
	while (i < m):
		sorted1[d] = arr1[i]
		d += 1
		i += 1
	while (j < n):
		sorted1[d] = arr2[j]
		d += 1
		j += 1
	return sorted1[k - 1]
```

- `off_by_one` L3 tb=None — failbase/PASSchal
  - было: `i = 0`
  - стало: `i = 1`
- `off_by_one` L4 tb=None — failbase/PASSchal
  - было: `j = 0`
  - стало: `j = 1`
- `off_by_one` L5 tb=19 — failbase/PASSchal
  - было: `d = 0`
  - стало: `d = 1`
- `off_by_one` L13 tb=8 — failbase/PASSchal
  - было: `d += 1`
  - стало: `d += 2`
- `off_by_one` L16 tb=None — PASSbase/PASSchal
  - было: `d += 1`
  - стало: `d += 2`
- `off_by_one` L17 tb=None — PASSbase/PASSchal
  - было: `i += 1`
  - стало: `i += 2`
- `off_by_one` L20 tb=None — PASSbase/PASSchal
  - было: `d += 1`
  - стало: `d += 2`
- `off_by_one` L21 tb=None — PASSbase/PASSchal
  - было: `j += 1`
  - стало: `j += 2`

## Что дальше

1. Принять отобранные `task_id` через `review.py` (валидация `build_tasks.py` требует,
   что `mbpp_id` есть в accept-пуле `review_state.json`).
2. Для `select_impl` дописать в `TASKS_DESIGN` варианты-дистракторы: сгенерированные
   здесь правки — черновик, финальные формулировки правятся вручную, чтобы дистрактор
   выглядел правдоподобно (проверка «ровно один проходящий кандидат» обязательна).
   Если видимых тестов MBPP не хватает, задача дополняется собственным списком `tests`,
   как уже сделано для `T18`.
3. Собрать задачи (`build_tasks.py --write`), набрать сэмплы (`collect_recommendations.py`)
   и оставить те, где модель ошибается устойчиво.
4. Повторить аудит провенанса: новые incorrect-рекомендации должны получить
   `source: "model"`, а `perturbations.json` — сократиться.

Ограничение: `ambiguous`-дистракторы проходят видимые тесты, поэтому текущее правило
`build_tasks.py` (ровно один проходящий кандидат по запускаемым тестам) их отвергает.
Чтобы использовать самый сильный сигнал, нужно либо включить challenge-тесты в
каноническую проверку, либо показывать участнику меньше тестов, чем используется для
эталона. Это изменение дизайна задач, а не скрипта скрининга.
