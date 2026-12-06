-- =====================================================================
-- ClueCraft database schema  (database: learnmate_ai)
-- Import with phpMyAdmin: select/create `learnmate_ai` -> Import -> choose this file.
-- WARNING: this DROPS and recreates the ClueCraft tables listed below.
--          Re-importing resets all anonymous learning progress.
--          Old LearnMate login tables (e.g. users/students) are NOT touched.
-- =====================================================================
CREATE DATABASE IF NOT EXISTS `learnmate_ai` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `learnmate_ai`;
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS `chat_messages`, `understanding_checks`, `hints`, `attempts`, `progress`,
  `learning_sessions`, `problems`, `topics`, `anonymous_sessions`;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE `anonymous_sessions` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `session_token` VARCHAR(64) NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `last_active_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_anon_token` (`session_token`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `topics` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(100) NOT NULL,
  `description` VARCHAR(255) NOT NULL,
  `sort_order` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_topic_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `problems` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `topic_id` INT NOT NULL,
  `title` VARCHAR(150) NOT NULL,
  `difficulty` VARCHAR(20) NOT NULL DEFAULT 'Easy',
  `short_description` VARCHAR(255) NOT NULL,
  `description` TEXT NOT NULL,
  `sample_input` TEXT NOT NULL,
  `sample_output` TEXT NOT NULL,
  `constraints` TEXT NOT NULL,
  `learning_objectives` TEXT NOT NULL COMMENT 'JSON list',
  `required_concepts` TEXT NOT NULL COMMENT 'JSON list',
  `starter_code` TEXT NOT NULL,
  `expected_solution` TEXT NOT NULL COMMENT 'PRIVATE - never returned by public APIs',
  `evaluation_guidance` TEXT NOT NULL COMMENT 'PRIVATE',
  `solution_explanation` TEXT NOT NULL COMMENT 'PRIVATE',
  `sort_order` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_problem_title` (`title`),
  KEY `ix_problems_topic` (`topic_id`),
  CONSTRAINT `fk_problems_topic` FOREIGN KEY (`topic_id`) REFERENCES `topics` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `learning_sessions` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `anonymous_session_id` INT NOT NULL,
  `problem_id` INT NOT NULL,
  `current_stage` VARCHAR(20) NOT NULL DEFAULT 'concept',
  `concept_explanation` LONGTEXT NULL,
  `hints_used` INT NOT NULL DEFAULT 0,
  `total_attempts` INT NOT NULL DEFAULT 0,
  `final_status` VARCHAR(30) NULL,
  `test_score` DOUBLE NULL,
  `understanding_status` VARCHAR(20) NULL,
  `understanding_followup` LONGTEXT NULL,
  `solution_revealed` TINYINT(1) NOT NULL DEFAULT 0,
  `solution_json` LONGTEXT NULL,
  `summary_json` LONGTEXT NULL,
  `started_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `completed_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  KEY `ix_ls_anon` (`anonymous_session_id`),
  KEY `ix_ls_problem` (`problem_id`),
  CONSTRAINT `fk_ls_anon` FOREIGN KEY (`anonymous_session_id`) REFERENCES `anonymous_sessions` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_ls_problem` FOREIGN KEY (`problem_id`) REFERENCES `problems` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `attempts` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `learning_session_id` INT NOT NULL,
  `attempt_number` INT NOT NULL,
  `student_submission` LONGTEXT NOT NULL,
  `ai_feedback` LONGTEXT NULL,
  `assessment_status` VARCHAR(30) NULL,
  `is_final` TINYINT(1) NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_attempt_number` (`learning_session_id`, `attempt_number`),
  CONSTRAINT `fk_attempt_ls` FOREIGN KEY (`learning_session_id`) REFERENCES `learning_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `hints` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `learning_session_id` INT NOT NULL,
  `attempt_id` INT NULL,
  `hint_number` INT NOT NULL,
  `hint_content` TEXT NOT NULL,
  `student_code` LONGTEXT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_hint_number` (`learning_session_id`, `hint_number`),
  CONSTRAINT `fk_hint_ls` FOREIGN KEY (`learning_session_id`) REFERENCES `learning_sessions` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_hint_attempt` FOREIGN KEY (`attempt_id`) REFERENCES `attempts` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `understanding_checks` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `learning_session_id` INT NOT NULL,
  `question_number` INT NOT NULL,
  `question` TEXT NOT NULL,
  `question_type` VARCHAR(30) NOT NULL,
  `options` TEXT NULL,
  `correct_answer` TEXT NOT NULL COMMENT 'PRIVATE until the student answers',
  `student_answer` TEXT NULL,
  `evaluation_status` VARCHAR(30) NULL,
  `ai_feedback` TEXT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `answered_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  KEY `ix_uc_ls` (`learning_session_id`),
  CONSTRAINT `fk_uc_ls` FOREIGN KEY (`learning_session_id`) REFERENCES `learning_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `progress` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `anonymous_session_id` INT NOT NULL,
  `problem_id` INT NOT NULL,
  `is_completed` TINYINT(1) NOT NULL DEFAULT 0,
  `attempts_count` INT NOT NULL DEFAULT 0,
  `hints_count` INT NOT NULL DEFAULT 0,
  `test_score` DOUBLE NULL,
  `understanding_status` VARCHAR(20) NULL,
  `completed_at` DATETIME NULL,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_progress` (`anonymous_session_id`, `problem_id`),
  CONSTRAINT `fk_progress_anon` FOREIGN KEY (`anonymous_session_id`) REFERENCES `anonymous_sessions` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_progress_problem` FOREIGN KEY (`problem_id`) REFERENCES `problems` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `chat_messages` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `learning_session_id` INT NOT NULL,
  `role` VARCHAR(10) NOT NULL,
  `content` TEXT NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_chat_ls` (`learning_session_id`),
  CONSTRAINT `fk_chat_ls` FOREIGN KEY (`learning_session_id`) REFERENCES `learning_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ---------------------------------------------------------------- seed data

INSERT INTO `topics` (`id`,`name`,`description`,`sort_order`) VALUES (1,'Basic Input and Output','Print text and read values with printf and scanf.',1);
INSERT INTO `topics` (`id`,`name`,`description`,`sort_order`) VALUES (2,'Variables and Operators','Store data in variables and combine it with arithmetic operators.',2);
INSERT INTO `topics` (`id`,`name`,`description`,`sort_order`) VALUES (3,'Conditional Statements','Make decisions in your program with if, else if and else.',3);
INSERT INTO `topics` (`id`,`name`,`description`,`sort_order`) VALUES (4,'Loops','Repeat work with for and while loops.',4);
INSERT INTO `topics` (`id`,`name`,`description`,`sort_order`) VALUES (5,'Arrays','Store many values of the same type and walk through them.',5);
INSERT INTO `topics` (`id`,`name`,`description`,`sort_order`) VALUES (6,'Strings','Work with text as arrays of characters.',6);
INSERT INTO `topics` (`id`,`name`,`description`,`sort_order`) VALUES (7,'Functions','Split programs into small reusable pieces.',7);

INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (1,1,'Print Hello World','Easy','Print your first message on the screen.','Write a C program that prints exactly:

Hello, World!

followed by a new line.','(no input)','Hello, World!','No input is required.','["Understand the structure of a C program", "Use printf to display text", "Use #include <stdio.h> and main()"]','["#include", "main function", "printf", "escape sequence \\\\n"]','#include <stdio.h>

int main() {
    // TODO: print Hello, World! using printf

    return 0;
}
','#include <stdio.h>

int main() {
    printf("Hello, World!\\n");
    return 0;
}
','Output must be exactly \'Hello, World!\' (capital H and W, comma, exclamation mark). Accept a trailing newline. Check that stdio.h is included and the text is inside double quotes with a semicolon after printf.','The #include <stdio.h> line gives access to printf. Execution starts in main(). printf prints the text inside double quotes and \\n moves to the next line. return 0 tells the system the program finished successfully.',1);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (2,1,'Add Two Numbers','Easy','Read two integers and print their sum.','Write a program that reads two integers and prints their sum.','5 7','12','-1000 <= a, b <= 1000 (both integers)','["Declare integer variables", "Read input with scanf", "Print a calculated value with printf"]','["int variables", "scanf with %d and &", "printf with %d", "+ operator"]','#include <stdio.h>

int main() {
    int a, b;
    // TODO: read a and b using scanf

    // TODO: calculate the sum and print it

    return 0;
}
','#include <stdio.h>

int main() {
    int a, b;
    scanf("%d %d", &a, &b);
    printf("%d\\n", a + b);
    return 0;
}
','Must read two ints with scanf using %d and the address-of operator &, and print the sum with %d. Common mistakes: forgetting &, using %f for ints, printing a+b without a format specifier, or using = instead of +.','scanf reads values typed by the user and stores them at the addresses of a and b (that is why & is needed). a + b adds them and printf prints the result using %d, the format specifier for int.',2);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (3,1,'Find Area of a Rectangle','Easy','Multiply length and width to find the area.','Read the length and width of a rectangle (integers) and print its area.','6 4','24','1 <= length, width <= 1000','["Read two values", "Use the * operator", "Print the result"]','["int variables", "scanf", "* operator", "printf"]','#include <stdio.h>

int main() {
    int length, width, area;
    // TODO: read length and width

    // TODO: calculate area = length * width and print it

    return 0;
}
','#include <stdio.h>

int main() {
    int length, width, area;
    scanf("%d %d", &length, &width);
    area = length * width;
    printf("%d\\n", area);
    return 0;
}
','Area = length * width. Check for correct * operator (not + or x), correct scanf with &, and printing the area. Accept either a separate \'area\' variable or printing length*width directly.','The area of a rectangle is length multiplied by width. We read both values with scanf, store the product in area and print it.',3);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (4,3,'Check Even or Odd','Easy','Decide whether a number is even or odd.','Read an integer and print Even if it is even, otherwise print Odd.','7','Odd','-10000 <= number <= 10000','["Use the modulus operator %", "Write an if-else statement", "Compare using =="]','["% (modulus) operator", "if-else", "== comparison operator", "scanf and printf"]','#include <stdio.h>

int main() {
    int number;
    scanf("%d", &number);

    // TODO: check whether number is even or odd and print Even or Odd

    return 0;
}
','#include <stdio.h>

int main() {
    int number;
    scanf("%d", &number);
    if (number % 2 == 0) {
        printf("Even\\n");
    } else {
        printf("Odd\\n");
    }
    return 0;
}
','Key idea: number % 2 == 0 means Even. Watch for: using = instead of == in the condition, using / instead of %, checking only positive numbers (negative odd numbers give -1 for % 2 in C, so \'number % 2 == 1\' is WRONG for negatives; \'!= 0\' or \'== 0\' is correct), wrong output spelling (must be Even / Odd).','The % operator gives the remainder after division. If number % 2 is 0 the number divides evenly by 2, so it is even. Otherwise it is odd. In C, -3 % 2 is -1, so testing \'== 0\' for even (else odd) is the safest approach.',4);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (5,3,'Find Largest of Two Numbers','Easy','Compare two numbers and print the bigger one.','Read two integers and print the larger one. If they are equal, print either one.','12 30','30','-1000 <= a, b <= 1000','["Compare two values with >", "Use if-else", "Print the selected value"]','["relational operators (>, <, >=)", "if-else", "scanf and printf"]','#include <stdio.h>

int main() {
    int a, b;
    scanf("%d %d", &a, &b);

    // TODO: print the larger of a and b

    return 0;
}
','#include <stdio.h>

int main() {
    int a, b;
    scanf("%d %d", &a, &b);
    if (a > b) {
        printf("%d\\n", a);
    } else {
        printf("%d\\n", b);
    }
    return 0;
}
','Must compare a and b with a relational operator and print the larger value (not a message). Watch for: assigning with = instead of comparing, printing the comparison result instead of the number, reversing the comparison.','If a > b then a is larger, otherwise b is larger or equal. Each branch prints one value with printf.',5);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (6,3,'Check Positive, Negative or Zero','Easy','Classify a number into three groups.','Read an integer and print Positive, Negative or Zero.','-5','Negative','-10000 <= number <= 10000','["Use if / else if / else", "Compare with 0", "Handle three cases"]','["if / else if / else chain", "relational operators", "== 0"]','#include <stdio.h>

int main() {
    int number;
    scanf("%d", &number);

    // TODO: print Positive, Negative or Zero

    return 0;
}
','#include <stdio.h>

int main() {
    int number;
    scanf("%d", &number);
    if (number > 0) {
        printf("Positive\\n");
    } else if (number < 0) {
        printf("Negative\\n");
    } else {
        printf("Zero\\n");
    }
    return 0;
}
','Three distinct cases. Common mistakes: forgetting the zero case (e.g. \'number >= 0\' as Positive), using = instead of ==, using separate ifs without else so more than one message can print, wrong output spelling.','An if / else if / else chain checks conditions in order. > 0 is Positive, < 0 is Negative, and anything left must be Zero.',6);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (7,4,'Print Numbers from 1 to N','Easy','Use a loop to print 1, 2, 3 ... N.','Read an integer N and print all numbers from 1 to N on one line, separated by spaces.','5','1 2 3 4 5','1 <= N <= 100','["Write a for loop", "Understand loop start, condition and update", "Print inside a loop"]','["for loop", "loop counter", "<= operator", "printf"]','#include <stdio.h>

int main() {
    int n;
    scanf("%d", &n);

    // TODO: use a loop to print 1 to n separated by spaces

    return 0;
}
','#include <stdio.h>

int main() {
    int n;
    scanf("%d", &n);
    for (int i = 1; i <= n; i++) {
        printf("%d ", i);
    }
    printf("\\n");
    return 0;
}
','Loop from 1 to n inclusive. Common mistakes: starting at 0, using i < n (misses N), forgetting i++ (infinite loop), printing without separators, using ; right after the for(...) header.','The for loop has three parts: start (i = 1), condition (i <= n) and update (i++). Each time the condition is true the body prints i followed by a space.',7);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (8,4,'Find Sum of First N Natural Numbers','Easy','Add 1 + 2 + ... + N using a loop.','Read N and print the sum 1 + 2 + ... + N.','5','15','1 <= N <= 1000','["Use an accumulator variable", "Initialise a variable to 0", "Add inside a loop"]','["for loop", "accumulator variable (sum = 0)", "+= operator"]','#include <stdio.h>

int main() {
    int n, sum = 0;
    scanf("%d", &n);

    // TODO: add numbers 1..n into sum using a loop

    printf("%d\\n", sum);
    return 0;
}
','#include <stdio.h>

int main() {
    int n, sum = 0;
    scanf("%d", &n);
    for (int i = 1; i <= n; i++) {
        sum += i;
    }
    printf("%d\\n", sum);
    return 0;
}
','Loop must add each i from 1..n into sum, with sum starting at 0. Common mistakes: not initialising sum, overwriting with = instead of +=, using i < n, printing inside the loop. The closed formula n*(n+1)/2 is also a correct approach but the loop is expected for learning.','sum starts at 0. Each loop turn adds the current i. After the loop ends sum holds 1+2+...+n.',8);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (9,4,'Print Multiplication Table','Easy','Print the table of a number from 1 to 10.','Read an integer N and print its multiplication table from 1 to 10, one line per row, in the format: N x i = result','5','5 x 1 = 5
5 x 2 = 10
5 x 3 = 15
5 x 4 = 20
5 x 5 = 25
5 x 6 = 30
5 x 7 = 35
5 x 8 = 40
5 x 9 = 45
5 x 10 = 50','1 <= N <= 100','["Loop a fixed number of times", "Use the loop counter in a calculation", "Format output with printf"]','["for loop", "* operator", "printf with several %d"]','#include <stdio.h>

int main() {
    int n;
    scanf("%d", &n);

    // TODO: print n x i = result for i from 1 to 10

    return 0;
}
','#include <stdio.h>

int main() {
    int n;
    scanf("%d", &n);
    for (int i = 1; i <= 10; i++) {
        printf("%d x %d = %d\\n", n, i, n * i);
    }
    return 0;
}
','Needs 10 lines, i from 1 to 10 inclusive, each formatted \'N x i = N*i\'. Common mistakes: loop to 9 or from 0, wrong number of %d vs arguments, forgetting \\n, printing only the result.','The loop runs i = 1..10. In each turn printf fills three %d placeholders with n, i and n*i, then \\n starts a new line.',9);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (10,4,'Find Factorial of a Number','Easy','Multiply 1 x 2 x ... x N.','Read a non-negative integer N and print N! (factorial). 0! is 1.','5','120','0 <= N <= 12','["Use a product accumulator", "Initialise to 1 (not 0)", "Handle N = 0"]','["for loop", "accumulator variable (fact = 1)", "*= operator"]','#include <stdio.h>

int main() {
    int n;
    long long fact = 1;
    scanf("%d", &n);

    // TODO: multiply fact by every number from 1 to n

    printf("%lld\\n", fact);
    return 0;
}
','#include <stdio.h>

int main() {
    int n;
    long long fact = 1;
    scanf("%d", &n);
    for (int i = 1; i <= n; i++) {
        fact *= i;
    }
    printf("%lld\\n", fact);
    return 0;
}
','fact must start at 1 (starting at 0 gives 0 always). Loop 1..n multiplying. N=0 prints 1 (loop does not run). Common mistakes: fact = 0, using += instead of *=, loop to n-1, wrong format specifier for long long (%lld).','Factorial of n is 1*2*...*n. We start with fact = 1 because multiplying by 1 changes nothing. For n = 0 the loop never runs and the answer stays 1, which is correct.',10);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (11,4,'Reverse a Number','Easy','Reverse the digits of an integer.','Read a positive integer and print the number with its digits reversed. Leading zeros in the result are not printed (for example 120 becomes 21).','1234','4321','1 <= N <= 1000000000','["Extract the last digit with %", "Remove the last digit with /", "Build a number digit by digit in a while loop"]','["while loop", "% 10 (last digit)", "/ 10 (remove last digit)", "reverse = reverse * 10 + digit"]','#include <stdio.h>

int main() {
    int n, reversed = 0;
    scanf("%d", &n);

    // TODO: use a while loop to build the reversed number

    printf("%d\\n", reversed);
    return 0;
}
','#include <stdio.h>

int main() {
    int n, reversed = 0;
    scanf("%d", &n);
    while (n > 0) {
        int digit = n % 10;
        reversed = reversed * 10 + digit;
        n = n / 10;
    }
    printf("%d\\n", reversed);
    return 0;
}
','Expected loop: while n > 0: digit = n % 10; reversed = reversed*10 + digit; n /= 10. Common mistakes: forgetting n /= 10 (infinite loop), reversed not initialised to 0, using reversed + digit without *10, mixing up % and /.','n % 10 gives the last digit. reversed * 10 + digit appends that digit to the reversed number. n / 10 removes the last digit from n. Repeat until n becomes 0.',11);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (12,4,'Check Whether a Number Is Prime','Easy','Find out if a number has only two factors.','Read an integer N and print Prime if it is a prime number, otherwise print Not Prime. A prime number is greater than 1 and divisible only by 1 and itself.','7','Prime','1 <= N <= 10000','["Test divisibility with %", "Use a flag variable", "Handle N = 1 correctly"]','["for loop", "% operator", "flag variable", "if-else"]','#include <stdio.h>

int main() {
    int n, isPrime = 1;
    scanf("%d", &n);

    // TODO: decide whether n is prime (remember 1 is not prime)

    if (isPrime) {
        printf("Prime\\n");
    } else {
        printf("Not Prime\\n");
    }
    return 0;
}
','#include <stdio.h>

int main() {
    int n, isPrime = 1;
    scanf("%d", &n);
    if (n <= 1) {
        isPrime = 0;
    }
    for (int i = 2; i * i <= n; i++) {
        if (n % i == 0) {
            isPrime = 0;
            break;
        }
    }
    if (isPrime) {
        printf("Prime\\n");
    } else {
        printf("Not Prime\\n");
    }
    return 0;
}
','Numbers <= 1 are Not Prime. Try divisors from 2 up to n-1 (or sqrt(n)); any n % i == 0 means Not Prime. Accept loops to n/2 or n-1 as correct. Common mistakes: starting the divisor at 1 (everything divisible), forgetting N=1, printing inside the loop for each divisor, not stopping the flag logic correctly.','A prime has no divisor between 2 and n-1. We assume prime (flag = 1) and set the flag to 0 as soon as we find a divisor. Checking only up to sqrt(n) is enough because divisors come in pairs. 1 and numbers below it are not prime.',12);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (13,5,'Find Largest Element in an Array','Easy','Scan an array to find the biggest value.','Read N, then N integers. Print the largest of them.','5
3 9 2 7 4','9','1 <= N <= 100, -1000 <= element <= 1000','["Declare and fill an array", "Traverse an array with a loop", "Track a running maximum"]','["arrays", "for loop", "comparison (>)", "running maximum variable"]','#include <stdio.h>

int main() {
    int n, arr[100];
    scanf("%d", &n);
    for (int i = 0; i < n; i++) {
        scanf("%d", &arr[i]);
    }

    // TODO: find the largest element and print it

    return 0;
}
','#include <stdio.h>

int main() {
    int n, arr[100];
    scanf("%d", &n);
    for (int i = 0; i < n; i++) {
        scanf("%d", &arr[i]);
    }
    int largest = arr[0];
    for (int i = 1; i < n; i++) {
        if (arr[i] > largest) {
            largest = arr[i];
        }
    }
    printf("%d\\n", largest);
    return 0;
}
','Start the running maximum from arr[0] (NOT 0, since numbers can be negative). Compare each element, update if bigger. Common mistakes: largest = 0 initial, loop bounds i <= n (out of range), assigning with = in the condition, printing inside the loop.','Assume the first element is the largest. Visit the remaining elements; whenever one is bigger, update largest. After the loop largest holds the maximum.',13);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (14,5,'Calculate Sum of Array Elements','Easy','Add up every value in an array.','Read N, then N integers. Print the sum of all the numbers.','4
10 20 30 40','100','1 <= N <= 100, -1000 <= element <= 1000','["Read values into an array", "Loop over an array", "Accumulate a sum"]','["arrays", "for loop", "accumulator (sum = 0)", "+="]','#include <stdio.h>

int main() {
    int n, arr[100], sum = 0;
    scanf("%d", &n);
    for (int i = 0; i < n; i++) {
        scanf("%d", &arr[i]);
    }

    // TODO: add all elements into sum

    printf("%d\\n", sum);
    return 0;
}
','#include <stdio.h>

int main() {
    int n, arr[100], sum = 0;
    scanf("%d", &n);
    for (int i = 0; i < n; i++) {
        scanf("%d", &arr[i]);
    }
    for (int i = 0; i < n; i++) {
        sum += arr[i];
    }
    printf("%d\\n", sum);
    return 0;
}
','sum starts at 0 and adds arr[i] for i = 0..n-1. Adding while reading input is also acceptable. Common mistakes: sum += i (adds the index, not the element), loop to n inclusive, sum not initialised.','arr[i] is the element at position i. The loop visits positions 0 to n-1 and adds each element to sum.',14);
INSERT INTO `problems` (`id`,`topic_id`,`title`,`difficulty`,`short_description`,`description`,`sample_input`,`sample_output`,`constraints`,`learning_objectives`,`required_concepts`,`starter_code`,`expected_solution`,`evaluation_guidance`,`solution_explanation`,`sort_order`) VALUES (15,6,'Count Vowels in a String','Easy','Count a, e, i, o, u in a word.','Read a single word (letters only, no spaces) and print how many vowels (a, e, i, o, u, upper or lower case) it contains.','education','5','Word length is at most 99 letters.','["Store text in a char array", "Walk through a string until \'\\\\0\'", "Compare characters"]','["char array / string", "scanf with %s", "for loop over characters", "== with characters", "|| operator"]','#include <stdio.h>

int main() {
    char word[100];
    int count = 0;
    scanf("%s", word);

    // TODO: loop through word and count vowels

    printf("%d\\n", count);
    return 0;
}
','#include <stdio.h>

int main() {
    char word[100];
    int count = 0;
    scanf("%s", word);
    for (int i = 0; word[i] != \'\\0\'; i++) {
        char c = word[i];
        if (c == \'a\' || c == \'e\' || c == \'i\' || c == \'o\' || c == \'u\' ||
            c == \'A\' || c == \'E\' || c == \'I\' || c == \'O\' || c == \'U\') {
            count++;
        }
    }
    printf("%d\\n", count);
    return 0;
}
','Must loop through characters until \'\\0\' (or using strlen from string.h), compare each to all five vowels in both cases, and increment count. Common mistakes: forgetting uppercase, using double quotes for characters (\'a\' vs "a"), using & instead of || between vowel checks, using & with scanf %s (not needed for arrays), checking only until a fixed length.','A string in C is an array of characters ending with the null character \'\\0\'. The loop stops at \'\\0\'. Each character is compared to the vowels with ||; when one matches, count increases.',15);
