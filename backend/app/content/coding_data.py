"""Coding practice bank. Every Python solution is executed against `tests`, and every Java solution is
compiled and run against `java_check` by tests/test_content.py. These are practice problems written for
this app; they are NOT claimed to be questions asked by any company."""
import json

TOPICS = ["Arrays", "Strings", "Searching", "Sorting", "Linked Lists", "Stacks", "Queues", "Trees",
          "Graphs", "Recursion", "Dynamic Programming", "Hashing", "Greedy Algorithms", "Basic Mathematics"]

COMPANY_FOCUS = {
    "Google": ["Graphs", "Dynamic Programming", "Trees", "Recursion", "Strings"],
    "Amazon": ["Arrays", "Trees", "Graphs", "Hashing", "Stacks"],
    "Microsoft": ["Linked Lists", "Trees", "Strings", "Arrays", "Dynamic Programming"],
    "TCS": ["Arrays", "Strings", "Sorting", "Searching", "Basic Mathematics"],
    "Infosys": ["Arrays", "Strings", "Searching", "Sorting", "Basic Mathematics"],
    "Accenture": ["Arrays", "Strings", "Sorting"],
    "Wipro": ["Arrays", "Strings", "Searching"],
    "Cognizant": ["Arrays", "Strings", "Sorting", "Hashing"],
}
COMPANY_NOTE = ("These are topic areas that preparation guides commonly associate with each company. They are a study "
                "guide, not a list of questions the company asked. Real interviews vary by role, year and interviewer.")

PROBLEMS = [
 {
  "id": "arr-max-subarray", "topic": "Arrays", "title": "Maximum Subarray Sum", "difficulty": "Medium",
  "statement": "Given an integer array nums (it can contain negative numbers), find the contiguous subarray with the largest sum and return that sum.",
  "examples": [{"input": "nums = [-2,1,-3,4,-1,2,1,-5,4]", "output": "6", "note": "The subarray [4,-1,2,1] has the largest sum."},
               {"input": "nums = [-3,-1,-2]", "output": "-1", "note": "All numbers are negative, so the best is the single largest number."}],
  "constraints": ["1 <= nums.length <= 100000", "-10^4 <= nums[i] <= 10^4"],
  "hints": ["At each position, decide: extend the previous subarray or start fresh here?", "You only need the best sum ending at the previous index."],
  "python": "def max_subarray(nums):\n    best = cur = nums[0]\n    for x in nums[1:]:\n        cur = max(x, cur + x)   # extend or restart\n        best = max(best, cur)\n    return best\n",
  "java": "class Solution {\n    public static int maxSubArray(int[] nums) {\n        int best = nums[0], cur = nums[0];\n        for (int i = 1; i < nums.length; i++) {\n            cur = Math.max(nums[i], cur + nums[i]); // extend or restart\n            best = Math.max(best, cur);\n        }\n        return best;\n    }\n}\n",
  "explanation": "This is Kadane's algorithm. `cur` is the best sum of a subarray that ends at the current element. If the running sum becomes worse than the element alone, starting fresh is better. `best` remembers the largest `cur` seen.",
  "time": "O(n)", "space": "O(1)", "similar": ["Maximum Product Subarray", "Best Time to Buy and Sell Stock"],
  "entry": "max_subarray", "tests": [[[[-2,1,-3,4,-1,2,1,-5,4]], 6], [[[-3,-1,-2]], -1], [[[5]], 5], [[[1,2,3]], 6]],
  "java_check": "eq(S(Solution.maxSubArray(new int[]{-2,1,-3,4,-1,2,1,-5,4})), \"6\"); eq(S(Solution.maxSubArray(new int[]{-3,-1,-2})), \"-1\"); eq(S(Solution.maxSubArray(new int[]{5})), \"5\");",
 },
 {
  "id": "str-palindrome", "topic": "Strings", "title": "Valid Palindrome", "difficulty": "Easy",
  "statement": "A phrase is a palindrome if, after ignoring everything that is not a letter or digit and ignoring upper/lower case, it reads the same forwards and backwards. Given a string s, return true if it is a palindrome.",
  "examples": [{"input": "s = \"A man, a plan, a canal: Panama\"", "output": "true", "note": "Becomes \"amanaplanacanalpanama\"."},
               {"input": "s = \"race a car\"", "output": "false", "note": ""}],
  "constraints": ["1 <= s.length <= 200000"],
  "hints": ["Use two pointers, one from each end.", "Skip characters that are not letters or digits."],
  "python": "def is_palindrome(s):\n    i, j = 0, len(s) - 1\n    while i < j:\n        while i < j and not s[i].isalnum():\n            i += 1\n        while i < j and not s[j].isalnum():\n            j -= 1\n        if s[i].lower() != s[j].lower():\n            return False\n        i += 1\n        j -= 1\n    return True\n",
  "java": "class Solution {\n    public static boolean isPalindrome(String s) {\n        int i = 0, j = s.length() - 1;\n        while (i < j) {\n            while (i < j && !Character.isLetterOrDigit(s.charAt(i))) i++;\n            while (i < j && !Character.isLetterOrDigit(s.charAt(j))) j--;\n            if (Character.toLowerCase(s.charAt(i)) != Character.toLowerCase(s.charAt(j))) return false;\n            i++;\n            j--;\n        }\n        return true;\n    }\n}\n",
  "explanation": "Two pointers walk towards each other. Each skips characters that do not count, then compares the two letters ignoring case. Any mismatch means it is not a palindrome.",
  "time": "O(n)", "space": "O(1)", "similar": ["Longest Palindromic Substring", "Valid Anagram"],
  "entry": "is_palindrome", "tests": [[["A man, a plan, a canal: Panama"], True], [["race a car"], False], [[" "], True], [["0P"], False]],
  "java_check": "eq(S(Solution.isPalindrome(\"A man, a plan, a canal: Panama\")), \"true\"); eq(S(Solution.isPalindrome(\"race a car\")), \"false\"); eq(S(Solution.isPalindrome(\" \")), \"true\"); eq(S(Solution.isPalindrome(\"0P\")), \"false\");",
 },
 {
  "id": "search-binary", "topic": "Searching", "title": "Binary Search", "difficulty": "Easy",
  "statement": "Given an array nums sorted in ascending order and an integer target, return the index of target in nums, or -1 if it is not present.",
  "examples": [{"input": "nums = [-1,0,3,5,9,12], target = 9", "output": "4", "note": ""},
               {"input": "nums = [-1,0,3,5,9,12], target = 2", "output": "-1", "note": "2 is not in the array."}],
  "constraints": ["1 <= nums.length <= 10000", "All values are distinct and sorted ascending"],
  "hints": ["Look at the middle element. Which half can you throw away?", "Use lo + (hi - lo) / 2 to avoid overflow in Java."],
  "python": "def binary_search(nums, target):\n    lo, hi = 0, len(nums) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if nums[mid] == target:\n            return mid\n        if nums[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid - 1\n    return -1\n",
  "java": "class Solution {\n    public static int search(int[] nums, int target) {\n        int lo = 0, hi = nums.length - 1;\n        while (lo <= hi) {\n            int mid = lo + (hi - lo) / 2;\n            if (nums[mid] == target) return mid;\n            if (nums[mid] < target) lo = mid + 1;\n            else hi = mid - 1;\n        }\n        return -1;\n    }\n}\n",
  "explanation": "Each step compares the target with the middle value and discards half of the remaining range, so the search space halves every time.",
  "time": "O(log n)", "space": "O(1)", "similar": ["Search Insert Position", "Find First and Last Position of Element"],
  "entry": "binary_search", "tests": [[[[-1,0,3,5,9,12], 9], 4], [[[-1,0,3,5,9,12], 2], -1], [[[5], 5], 0], [[[1,3], 3], 1]],
  "java_check": "eq(S(Solution.search(new int[]{-1,0,3,5,9,12}, 9)), \"4\"); eq(S(Solution.search(new int[]{-1,0,3,5,9,12}, 2)), \"-1\"); eq(S(Solution.search(new int[]{5}, 5)), \"0\"); eq(S(Solution.search(new int[]{1,3}, 3)), \"1\");",
 },
 {
  "id": "sort-merge-intervals", "topic": "Sorting", "title": "Merge Intervals", "difficulty": "Medium",
  "statement": "Given a list of intervals [start, end], merge all overlapping intervals and return the non-overlapping intervals that cover the same ranges, sorted by start.",
  "examples": [{"input": "intervals = [[1,3],[2,6],[8,10],[15,18]]", "output": "[[1,6],[8,10],[15,18]]", "note": "[1,3] and [2,6] overlap."},
               {"input": "intervals = [[1,4],[4,5]]", "output": "[[1,5]]", "note": "Touching intervals count as overlapping."}],
  "constraints": ["1 <= intervals.length <= 10000", "0 <= start <= end <= 10000"],
  "hints": ["Sort by start first.", "Compare each interval only with the last merged one."],
  "python": "def merge(intervals):\n    intervals = sorted(intervals)\n    merged = []\n    for start, end in intervals:\n        if merged and start <= merged[-1][1]:\n            merged[-1][1] = max(merged[-1][1], end)\n        else:\n            merged.append([start, end])\n    return merged\n",
  "java": "import java.util.*;\n\nclass Solution {\n    public static int[][] merge(int[][] intervals) {\n        Arrays.sort(intervals, (a, b) -> Integer.compare(a[0], b[0]));\n        List<int[]> merged = new ArrayList<>();\n        for (int[] cur : intervals) {\n            if (!merged.isEmpty() && cur[0] <= merged.get(merged.size() - 1)[1]) {\n                int[] last = merged.get(merged.size() - 1);\n                last[1] = Math.max(last[1], cur[1]);\n            } else {\n                merged.add(new int[]{cur[0], cur[1]});\n            }\n        }\n        return merged.toArray(new int[0][]);\n    }\n}\n",
  "explanation": "After sorting by start, any interval that overlaps must overlap with the most recently merged interval, so one pass is enough.",
  "time": "O(n log n)", "space": "O(n)", "similar": ["Insert Interval", "Meeting Rooms II"],
  "entry": "merge", "tests": [[[[[1,3],[2,6],[8,10],[15,18]]], [[1,6],[8,10],[15,18]]], [[[[1,4],[4,5]]], [[1,5]]], [[[[5,6],[1,2]]], [[1,2],[5,6]]], [[[[1,10],[2,3]]], [[1,10]]]],
  "java_check": "eq(S(Solution.merge(new int[][]{{1,3},{2,6},{8,10},{15,18}})), \"[[1, 6], [8, 10], [15, 18]]\"); eq(S(Solution.merge(new int[][]{{1,4},{4,5}})), \"[[1, 5]]\"); eq(S(Solution.merge(new int[][]{{1,10},{2,3}})), \"[[1, 10]]\");",
 },
 {
  "id": "ll-reverse", "topic": "Linked Lists", "title": "Reverse a Linked List", "difficulty": "Easy",
  "statement": "Given the head of a singly linked list, reverse the list and return the new head.",
  "examples": [{"input": "1 -> 2 -> 3 -> 4 -> 5", "output": "5 -> 4 -> 3 -> 2 -> 1", "note": ""},
               {"input": "(empty list)", "output": "(empty list)", "note": ""}],
  "constraints": ["0 <= number of nodes <= 5000"],
  "hints": ["Keep three references: previous, current and next.", "Save current.next before you change it."],
  "python": "class ListNode:\n    def __init__(self, val=0, next=None):\n        self.val = val\n        self.next = next\n\n\ndef reverse_list(head):\n    prev = None\n    while head:\n        nxt = head.next   # remember the rest of the list\n        head.next = prev  # point backwards\n        prev = head\n        head = nxt\n    return prev\n",
  "java": "class ListNode {\n    int val;\n    ListNode next;\n    ListNode(int val) { this.val = val; }\n}\n\nclass Solution {\n    public static ListNode reverseList(ListNode head) {\n        ListNode prev = null;\n        while (head != null) {\n            ListNode next = head.next; // remember the rest\n            head.next = prev;          // point backwards\n            prev = head;\n            head = next;\n        }\n        return prev;\n    }\n}\n",
  "explanation": "Walk down the list once. For each node, flip its pointer to the previous node. When you finish, `prev` is the old tail, which is the new head.",
  "time": "O(n)", "space": "O(1)", "similar": ["Reverse Linked List II", "Palindrome Linked List"],
  "entry": "reverse_list", "adapter": "linked_list", "tests": [[[[1,2,3,4,5]], [5,4,3,2,1]], [[[]], []], [[[7]], [7]], [[[1,2]], [2,1]]],
  "java_helpers": "static String vals(ListNode n){ StringBuilder sb=new StringBuilder(\"[\"); while(n!=null){ sb.append(n.val); n=n.next; if(n!=null) sb.append(\", \"); } return sb.append(\"]\").toString(); }",
  "java_check": "ListNode h=new ListNode(1); h.next=new ListNode(2); h.next.next=new ListNode(3); eq(vals(Solution.reverseList(h)), \"[3, 2, 1]\"); eq(vals(Solution.reverseList(null)), \"[]\");",
 },
 {
  "id": "stack-parentheses", "topic": "Stacks", "title": "Valid Parentheses", "difficulty": "Easy",
  "statement": "Given a string containing only the characters ()[]{}, decide whether the brackets are valid: every opening bracket is closed by the same type, in the correct order.",
  "examples": [{"input": "s = \"()[]{}\"", "output": "true", "note": ""}, {"input": "s = \"(]\"", "output": "false", "note": ""}, {"input": "s = \"([)]\"", "output": "false", "note": "Wrong closing order."}],
  "constraints": ["1 <= s.length <= 10000"],
  "hints": ["The most recent opening bracket must be closed first. Which data structure behaves like that?"],
  "python": "def is_valid(s):\n    pairs = {')': '(', ']': '[', '}': '{'}\n    stack = []\n    for ch in s:\n        if ch in pairs:\n            if not stack or stack.pop() != pairs[ch]:\n                return False\n        else:\n            stack.append(ch)\n    return not stack\n",
  "java": "import java.util.*;\n\nclass Solution {\n    public static boolean isValid(String s) {\n        Deque<Character> stack = new ArrayDeque<>();\n        for (char ch : s.toCharArray()) {\n            if (ch == '(' || ch == '[' || ch == '{') {\n                stack.push(ch);\n            } else {\n                if (stack.isEmpty()) return false;\n                char open = stack.pop();\n                if ((ch == ')' && open != '(') || (ch == ']' && open != '[') || (ch == '}' && open != '{')) return false;\n            }\n        }\n        return stack.isEmpty();\n    }\n}\n",
  "explanation": "Push every opening bracket. For a closing bracket, the top of the stack must be its matching opener. At the end the stack must be empty, otherwise some bracket was never closed.",
  "time": "O(n)", "space": "O(n)", "similar": ["Minimum Add to Make Parentheses Valid", "Longest Valid Parentheses"],
  "entry": "is_valid", "tests": [[["()[]{}"], True], [["(]"], False], [["([)]"], False], [["{[]}"], True], [["("], False], [["]"], False]],
  "java_check": "eq(S(Solution.isValid(\"()[]{}\")), \"true\"); eq(S(Solution.isValid(\"(]\")), \"false\"); eq(S(Solution.isValid(\"([)]\")), \"false\"); eq(S(Solution.isValid(\"{[]}\")), \"true\"); eq(S(Solution.isValid(\"(\")), \"false\"); eq(S(Solution.isValid(\"]\")), \"false\");",
 },
 {
  "id": "queue-sliding-max", "topic": "Queues", "title": "Sliding Window Maximum", "difficulty": "Hard",
  "statement": "You are given an array nums and a window size k. The window slides from the far left to the far right, one position at a time. Return the maximum value in each window position.",
  "examples": [{"input": "nums = [1,3,-1,-3,5,3,6,7], k = 3", "output": "[3,3,5,5,6,7]", "note": ""}],
  "constraints": ["1 <= k <= nums.length <= 100000"],
  "hints": ["Brute force is O(n*k). Can you keep candidates in a queue?", "Use a double-ended queue holding indices whose values are in decreasing order."],
  "python": "from collections import deque\n\n\ndef max_sliding_window(nums, k):\n    dq, out = deque(), []          # dq holds indices; values decrease from front to back\n    for i, x in enumerate(nums):\n        while dq and nums[dq[-1]] <= x:\n            dq.pop()               # smaller values can never be the maximum again\n        dq.append(i)\n        if dq[0] <= i - k:\n            dq.popleft()           # front index left the window\n        if i >= k - 1:\n            out.append(nums[dq[0]])\n    return out\n",
  "java": "import java.util.*;\n\nclass Solution {\n    public static int[] maxSlidingWindow(int[] nums, int k) {\n        Deque<Integer> dq = new ArrayDeque<>(); // indices, values decreasing\n        int[] out = new int[nums.length - k + 1];\n        for (int i = 0; i < nums.length; i++) {\n            while (!dq.isEmpty() && nums[dq.peekLast()] <= nums[i]) dq.pollLast();\n            dq.offerLast(i);\n            if (dq.peekFirst() <= i - k) dq.pollFirst();\n            if (i >= k - 1) out[i - k + 1] = nums[dq.peekFirst()];\n        }\n        return out;\n    }\n}\n",
  "explanation": "A deque keeps indices of useful candidates in decreasing value order. The front is always the maximum of the current window. Each index is added and removed at most once, giving linear time.",
  "time": "O(n)", "space": "O(k)", "similar": ["Min Stack", "Moving Average from Data Stream"],
  "entry": "max_sliding_window", "tests": [[[[1,3,-1,-3,5,3,6,7], 3], [3,3,5,5,6,7]], [[[1], 1], [1]], [[[9,8,7], 2], [9,8]], [[[1,2,3], 3], [3]]],
  "java_check": "eq(S(Solution.maxSlidingWindow(new int[]{1,3,-1,-3,5,3,6,7}, 3)), \"[3, 3, 5, 5, 6, 7]\"); eq(S(Solution.maxSlidingWindow(new int[]{1}, 1)), \"[1]\"); eq(S(Solution.maxSlidingWindow(new int[]{9,8,7}, 2)), \"[9, 8]\");",
 },
 {
  "id": "tree-max-depth", "topic": "Trees", "title": "Maximum Depth of a Binary Tree", "difficulty": "Easy",
  "statement": "Given the root of a binary tree, return its maximum depth: the number of nodes on the longest path from the root down to a leaf.",
  "examples": [{"input": "root = [3,9,20,null,null,15,7]", "output": "3", "note": ""}, {"input": "root = []", "output": "0", "note": ""}],
  "constraints": ["0 <= number of nodes <= 10000"],
  "hints": ["The depth of a tree is 1 + the larger depth of its two subtrees."],
  "python": "class TreeNode:\n    def __init__(self, val=0, left=None, right=None):\n        self.val = val\n        self.left = left\n        self.right = right\n\n\ndef max_depth(root):\n    if root is None:\n        return 0\n    return 1 + max(max_depth(root.left), max_depth(root.right))\n",
  "java": "class TreeNode {\n    int val;\n    TreeNode left, right;\n    TreeNode(int val) { this.val = val; }\n    TreeNode(int val, TreeNode left, TreeNode right) { this.val = val; this.left = left; this.right = right; }\n}\n\nclass Solution {\n    public static int maxDepth(TreeNode root) {\n        if (root == null) return 0;\n        return 1 + Math.max(maxDepth(root.left), maxDepth(root.right));\n    }\n}\n",
  "explanation": "An empty tree has depth 0. Otherwise the answer is one (for the root) plus the deeper of the left and right subtrees. This is a natural recursion.",
  "time": "O(n)", "space": "O(h), where h is the tree height", "similar": ["Minimum Depth of Binary Tree", "Balanced Binary Tree"],
  "entry": "max_depth", "adapter": "tree", "tests": [[[[3,9,20,None,None,15,7]], 3], [[[]], 0], [[[1,None,2]], 2], [[[1]], 1]],
  "java_check": "eq(S(Solution.maxDepth(new TreeNode(3, new TreeNode(9), new TreeNode(20, new TreeNode(15), new TreeNode(7))))), \"3\"); eq(S(Solution.maxDepth(null)), \"0\"); eq(S(Solution.maxDepth(new TreeNode(1, null, new TreeNode(2)))), \"2\");",
 },
 {
  "id": "graph-islands", "topic": "Graphs", "title": "Number of Islands", "difficulty": "Medium",
  "statement": "You are given a grid of '1' (land) and '0' (water). An island is a group of land cells connected horizontally or vertically. Return the number of islands.",
  "examples": [{"input": "grid = [\"11000\",\"11000\",\"00100\",\"00011\"]", "output": "3", "note": ""}],
  "constraints": ["1 <= rows, columns <= 300"],
  "hints": ["When you find land, explore everything connected to it.", "Mark visited cells so you do not count them again."],
  "python": "def num_islands(grid):\n    rows, cols = len(grid), len(grid[0])\n    seen = set()\n    count = 0\n    for r in range(rows):\n        for c in range(cols):\n            if grid[r][c] == '1' and (r, c) not in seen:\n                count += 1\n                stack = [(r, c)]\n                seen.add((r, c))\n                while stack:\n                    x, y = stack.pop()\n                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):\n                        nx, ny = x + dx, y + dy\n                        if 0 <= nx < rows and 0 <= ny < cols and grid[nx][ny] == '1' and (nx, ny) not in seen:\n                            seen.add((nx, ny))\n                            stack.append((nx, ny))\n    return count\n",
  "java": "class Solution {\n    public static int numIslands(char[][] grid) {\n        int count = 0;\n        for (int r = 0; r < grid.length; r++) {\n            for (int c = 0; c < grid[0].length; c++) {\n                if (grid[r][c] == '1') {\n                    count++;\n                    sink(grid, r, c);\n                }\n            }\n        }\n        return count;\n    }\n\n    // Depth-first search: turn connected land into water so it is not counted again.\n    private static void sink(char[][] g, int r, int c) {\n        if (r < 0 || c < 0 || r >= g.length || c >= g[0].length || g[r][c] != '1') return;\n        g[r][c] = '0';\n        sink(g, r + 1, c);\n        sink(g, r - 1, c);\n        sink(g, r, c + 1);\n        sink(g, r, c - 1);\n    }\n}\n",
  "explanation": "Scan every cell. Each time you meet unvisited land, you have found a new island, so add one and flood-fill all connected land (DFS/BFS). Every cell is visited once.",
  "time": "O(rows × cols)", "space": "O(rows × cols) in the worst case", "similar": ["Max Area of Island", "Surrounded Regions"],
  "entry": "num_islands", "tests": [[[["11000","11000","00100","00011"]], 3], [[["111","010","111"]], 1], [[["000"]], 0], [[["101","010","101"]], 5]],
  "java_check": "eq(S(Solution.numIslands(new char[][]{\"11000\".toCharArray(),\"11000\".toCharArray(),\"00100\".toCharArray(),\"00011\".toCharArray()})), \"3\"); eq(S(Solution.numIslands(new char[][]{\"101\".toCharArray(),\"010\".toCharArray(),\"101\".toCharArray()})), \"5\");",
 },
 {
  "id": "rec-subsets", "topic": "Recursion", "title": "Generate All Subsets", "difficulty": "Medium",
  "statement": "Given an array of distinct integers nums, return all possible subsets (the power set). The order of subsets does not matter.",
  "examples": [{"input": "nums = [1,2,3]", "output": "[[],[1],[2],[1,2],[3],[1,3],[2,3],[1,2,3]]", "note": "2^3 = 8 subsets."}],
  "constraints": ["1 <= nums.length <= 10", "All elements are distinct"],
  "hints": ["For each element you make a choice: include it or skip it.", "Build the answer by recursion, undoing your choice afterwards (backtracking)."],
  "python": "def subsets(nums):\n    result = []\n\n    def backtrack(i, current):\n        if i == len(nums):\n            result.append(current[:])\n            return\n        backtrack(i + 1, current)          # skip nums[i]\n        current.append(nums[i])            # include nums[i]\n        backtrack(i + 1, current)\n        current.pop()                      # undo the choice\n\n    backtrack(0, [])\n    return result\n",
  "java": "import java.util.*;\n\nclass Solution {\n    public static List<List<Integer>> subsets(int[] nums) {\n        List<List<Integer>> result = new ArrayList<>();\n        backtrack(nums, 0, new ArrayList<>(), result);\n        return result;\n    }\n\n    private static void backtrack(int[] nums, int i, List<Integer> cur, List<List<Integer>> result) {\n        if (i == nums.length) {\n            result.add(new ArrayList<>(cur));\n            return;\n        }\n        backtrack(nums, i + 1, cur, result);   // skip\n        cur.add(nums[i]);                      // include\n        backtrack(nums, i + 1, cur, result);\n        cur.remove(cur.size() - 1);            // undo\n    }\n}\n",
  "explanation": "Every element is either in a subset or not, so there are 2^n subsets. The recursion explores both choices for each element; copying `current` at the end records one subset.",
  "time": "O(n × 2^n)", "space": "O(n) recursion depth, excluding the output", "similar": ["Subsets II", "Permutations", "Combination Sum"],
  "entry": "subsets", "compare": "sorted_nested", "tests": [[[[1,2,3]], [[],[1],[2],[1,2],[3],[1,3],[2,3],[1,2,3]]], [[[0]], [[],[0]]], [[[4,5]], [[],[4],[5],[4,5]]]],
  "java_helpers": "static String sortedStr(java.util.List<java.util.List<Integer>> l){ java.util.List<String> s=new java.util.ArrayList<>(); for(var x: l){ s.add(x.toString()); } java.util.Collections.sort(s); return s.toString(); }",
  "java_check": "eq(sortedStr(Solution.subsets(new int[]{1,2})), \"[[1, 2], [1], [2], []]\"); eq(String.valueOf(Solution.subsets(new int[]{1,2,3}).size()), \"8\");",
 },
 {
  "id": "dp-coin-change", "topic": "Dynamic Programming", "title": "Coin Change", "difficulty": "Medium",
  "statement": "Given coin denominations coins and a target amount, return the fewest coins needed to make that amount. If it is impossible, return -1. You may use each coin any number of times.",
  "examples": [{"input": "coins = [1,2,5], amount = 11", "output": "3", "note": "5 + 5 + 1"}, {"input": "coins = [2], amount = 3", "output": "-1", "note": ""}],
  "constraints": ["1 <= coins.length <= 12", "0 <= amount <= 10000"],
  "hints": ["Let dp[a] be the fewest coins for amount a.", "dp[a] = 1 + min(dp[a - coin]) over all coins that fit."],
  "python": "def coin_change(coins, amount):\n    INF = amount + 1\n    dp = [0] + [INF] * amount\n    for a in range(1, amount + 1):\n        for coin in coins:\n            if coin <= a:\n                dp[a] = min(dp[a], dp[a - coin] + 1)\n    return dp[amount] if dp[amount] != INF else -1\n",
  "java": "import java.util.*;\n\nclass Solution {\n    public static int coinChange(int[] coins, int amount) {\n        int[] dp = new int[amount + 1];\n        Arrays.fill(dp, amount + 1);   // amount + 1 acts as 'impossible'\n        dp[0] = 0;\n        for (int a = 1; a <= amount; a++) {\n            for (int coin : coins) {\n                if (coin <= a) dp[a] = Math.min(dp[a], dp[a - coin] + 1);\n            }\n        }\n        return dp[amount] > amount ? -1 : dp[amount];\n    }\n}\n",
  "explanation": "Build answers from small amounts to large ones. To make amount a, try each coin as the last coin: you then need the best answer for a - coin plus one coin. Amounts that stay at the sentinel value cannot be made.",
  "time": "O(amount × number of coins)", "space": "O(amount)", "similar": ["Coin Change II", "Climbing Stairs", "Minimum Cost for Tickets"],
  "entry": "coin_change", "tests": [[[[1,2,5], 11], 3], [[[2], 3], -1], [[[1], 0], 0], [[[186,419,83,408], 6249], 20], [[[2,5,10,1], 27], 4]],
  "java_check": "eq(S(Solution.coinChange(new int[]{1,2,5}, 11)), \"3\"); eq(S(Solution.coinChange(new int[]{2}, 3)), \"-1\"); eq(S(Solution.coinChange(new int[]{1}, 0)), \"0\"); eq(S(Solution.coinChange(new int[]{186,419,83,408}, 6249)), \"20\");",
 },
 {
  "id": "hash-two-sum", "topic": "Hashing", "title": "Two Sum", "difficulty": "Easy",
  "statement": "Given an array of integers nums and an integer target, return the indices of the two numbers that add up to target. Exactly one valid pair exists, and you may not use the same element twice. Return the indices in increasing order.",
  "examples": [{"input": "nums = [2,7,11,15], target = 9", "output": "[0,1]", "note": "nums[0] + nums[1] = 9"}],
  "constraints": ["2 <= nums.length <= 10000", "Exactly one solution exists"],
  "hints": ["For each number x, what other number do you need?", "A hash map answers 'have I seen this number?' in O(1)."],
  "python": "def two_sum(nums, target):\n    seen = {}                      # value -> index\n    for i, x in enumerate(nums):\n        need = target - x\n        if need in seen:\n            return [seen[need], i]\n        seen[x] = i\n    return []\n",
  "java": "import java.util.*;\n\nclass Solution {\n    public static int[] twoSum(int[] nums, int target) {\n        Map<Integer, Integer> seen = new HashMap<>(); // value -> index\n        for (int i = 0; i < nums.length; i++) {\n            Integer j = seen.get(target - nums[i]);\n            if (j != null) return new int[]{j, i};\n            seen.put(nums[i], i);\n        }\n        return new int[0];\n    }\n}\n",
  "explanation": "Instead of checking every pair (O(n²)), remember each number's index in a hash map. For each new number, look up whether its complement was already seen.",
  "time": "O(n)", "space": "O(n)", "similar": ["3Sum", "Subarray Sum Equals K", "Group Anagrams"],
  "entry": "two_sum", "tests": [[[[2,7,11,15], 9], [0,1]], [[[3,2,4], 6], [1,2]], [[[3,3], 6], [0,1]], [[[-1,-2,-3,-4,-5], -8], [2,4]]],
  "java_check": "eq(S(Solution.twoSum(new int[]{2,7,11,15}, 9)), \"[0, 1]\"); eq(S(Solution.twoSum(new int[]{3,2,4}, 6)), \"[1, 2]\"); eq(S(Solution.twoSum(new int[]{3,3}, 6)), \"[0, 1]\");",
 },
 {
  "id": "greedy-jump", "topic": "Greedy Algorithms", "title": "Jump Game", "difficulty": "Medium",
  "statement": "You start at index 0 of an array nums. Each nums[i] is the maximum number of steps you can jump forward from position i. Return true if you can reach the last index.",
  "examples": [{"input": "nums = [2,3,1,1,4]", "output": "true", "note": ""}, {"input": "nums = [3,2,1,0,4]", "output": "false", "note": "You always get stuck at index 3."}],
  "constraints": ["1 <= nums.length <= 10000", "0 <= nums[i] <= 100000"],
  "hints": ["Track the farthest index you can reach so far.", "If your current index is beyond that, you are stuck."],
  "python": "def can_jump(nums):\n    farthest = 0\n    for i, step in enumerate(nums):\n        if i > farthest:\n            return False\n        farthest = max(farthest, i + step)\n    return True\n",
  "java": "class Solution {\n    public static boolean canJump(int[] nums) {\n        int farthest = 0;\n        for (int i = 0; i < nums.length; i++) {\n            if (i > farthest) return false;\n            farthest = Math.max(farthest, i + nums[i]);\n        }\n        return true;\n    }\n}\n",
  "explanation": "The greedy idea: you never need to decide a specific path, only how far you could possibly get. If you ever stand on an index beyond your farthest reach, the end is unreachable.",
  "time": "O(n)", "space": "O(1)", "similar": ["Jump Game II", "Gas Station"],
  "entry": "can_jump", "tests": [[[[2,3,1,1,4]], True], [[[3,2,1,0,4]], False], [[[0]], True], [[[0,1]], False], [[[1,0,1]], False]],
  "java_check": "eq(S(Solution.canJump(new int[]{2,3,1,1,4})), \"true\"); eq(S(Solution.canJump(new int[]{3,2,1,0,4})), \"false\"); eq(S(Solution.canJump(new int[]{0})), \"true\"); eq(S(Solution.canJump(new int[]{0,1})), \"false\");",
 },
 {
  "id": "math-count-primes", "topic": "Basic Mathematics", "title": "Count Primes", "difficulty": "Medium",
  "statement": "Given a non-negative integer n, return how many prime numbers are strictly less than n.",
  "examples": [{"input": "n = 10", "output": "4", "note": "The primes below 10 are 2, 3, 5 and 7."},
               {"input": "n = 2", "output": "0", "note": "There is no prime below 2."}],
  "constraints": ["0 <= n <= 5000000"],
  "hints": ["Checking every number for divisors is slow for large n.", "Cross out multiples of each prime starting from its square (Sieve of Eratosthenes)."],
  "python": "def count_primes(n):\n    if n < 3:\n        return 0\n    is_prime = [True] * n\n    is_prime[0] = is_prime[1] = False\n    p = 2\n    while p * p < n:\n        if is_prime[p]:\n            for multiple in range(p * p, n, p):\n                is_prime[multiple] = False\n        p += 1\n    return sum(is_prime)\n",
  "java": "class Solution {\n    public static int countPrimes(int n) {\n        if (n < 3) return 0;\n        boolean[] composite = new boolean[n];\n        int count = 0;\n        for (int i = 2; i < n; i++) {\n            if (!composite[i]) {\n                count++;\n                for (long j = (long) i * i; j < n; j += i) composite[(int) j] = true;\n            }\n        }\n        return count;\n    }\n}\n",
  "explanation": "The Sieve of Eratosthenes marks multiples of each prime as not prime. Any number left unmarked is prime. Starting at p*p is enough, because smaller multiples were already marked by smaller primes.",
  "time": "O(n log log n)", "space": "O(n)", "similar": ["Ugly Number", "Perfect Squares", "Count Primes in Range"],
  "entry": "count_primes", "tests": [[[10], 4], [[0], 0], [[1], 0], [[2], 0], [[3], 1], [[100], 25], [[1000], 168]],
  "java_check": "eq(S(Solution.countPrimes(10)), \"4\"); eq(S(Solution.countPrimes(0)), \"0\"); eq(S(Solution.countPrimes(2)), \"0\"); eq(S(Solution.countPrimes(3)), \"1\"); eq(S(Solution.countPrimes(100)), \"25\"); eq(S(Solution.countPrimes(1000)), \"168\");",
 },
]

_FORMATS = {"arr-max-subarray": ["An integer array nums.", "A single integer: the largest subarray sum."], "str-palindrome": ["A string s.", "true if s is a palindrome under the rules above, otherwise false."], "search-binary": ["A sorted integer array nums and an integer target.", "The index of target, or -1."], "sort-merge-intervals": ["A list of [start, end] pairs.", "The merged list of [start, end] pairs sorted by start."], "ll-reverse": ["The head node of a singly linked list.", "The head node of the reversed list."], "stack-parentheses": ["A string s made only of ()[]{} characters.", "true if the brackets are valid, otherwise false."], "queue-sliding-max": ["An integer array nums and an integer window size k.", "An array of the maximum of every window."], "tree-max-depth": ["The root node of a binary tree (may be empty).", "A single integer: the maximum depth."], "graph-islands": ["A grid of '1' (land) and '0' (water).", "A single integer: the number of islands."], "rec-subsets": ["An array nums of distinct integers.", "A list of all subsets, in any order."], "dp-coin-change": ["An integer array coins and an integer amount.", "The fewest coins needed, or -1 if impossible."], "hash-two-sum": ["An integer array nums and an integer target.", "Two indices [i, j] with i < j."], "greedy-jump": ["An integer array nums of maximum jump lengths.", "true if the last index can be reached, otherwise false."], "math-count-primes": ["A non-negative integer n.", "A single integer: how many primes are strictly less than n."]}
for _p in PROBLEMS:
    _p["input_format"], _p["output_format"] = _FORMATS[_p["id"]]


def _fmt_input(p: dict, args: list) -> str:
    if p.get("adapter"):
        return json.dumps(args[0])
    return ", ".join(json.dumps(a) for a in args)


def public_view(p: dict, with_solution: bool = False) -> dict:
    """Strip tests/checks; hide solutions unless explicitly requested."""
    hidden = {"tests", "java_check", "java_helpers", "entry", "adapter", "compare"}
    out = {k: v for k, v in p.items() if k not in hidden}
    if not with_solution:
        for k in ("python", "java", "explanation", "time", "space"):
            out.pop(k, None)
    out["test_cases"] = [{"input": _fmt_input(p, args), "expected": json.dumps(exp)} for args, exp in p["tests"][:4]]
    out["provenance"] = "practice_problem"
    return out
