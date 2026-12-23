CREATE DATABASE  IF NOT EXISTS `ncnu_se` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci */ /*!80016 DEFAULT ENCRYPTION='N' */;
USE `ncnu_se`;
-- MySQL dump 10.13  Distrib 8.0.46, for Win64 (x86_64)
--
-- Host: 127.0.0.1    Database: ncnu_se
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `course_conflict_log`
--

DROP TABLE IF EXISTS `course_conflict_log`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `course_conflict_log` (
  `log_id` bigint NOT NULL AUTO_INCREMENT,
  `logged_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `action_name` varchar(10) NOT NULL,
  `requested_name` text NOT NULL,
  `teacher_name` text NOT NULL,
  `room_name` text NOT NULL,
  `requested_day` date NOT NULL,
  `starts_at` time NOT NULL,
  `ends_at` time NOT NULL,
  `conflict_detail` text NOT NULL,
  PRIMARY KEY (`log_id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `course_conflict_log`
--

LOCK TABLES `course_conflict_log` WRITE;
/*!40000 ALTER TABLE `course_conflict_log` DISABLE KEYS */;
INSERT INTO `course_conflict_log` VALUES (1,'2026-12-16 17:26:43','修改','經濟學','測試老師','428','2027-01-30','13:00:00','15:00:00','教室衝突｜會計學／測試老師二／428（13:00:00～15:00:00）'),(2,'2026-12-16 17:26:52','修改','經濟學','測試老師','428','2027-01-30','13:00:00','15:00:00','教室衝突｜會計學／測試老師二／428（13:00:00～15:00:00）');
/*!40000 ALTER TABLE `course_conflict_log` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `courses`
--

DROP TABLE IF EXISTS `courses`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `courses` (
  `course_id` int NOT NULL AUTO_INCREMENT,
  `course_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `teacher_id` int NOT NULL,
  `room_id` int NOT NULL,
  `course_date` date NOT NULL,
  `start_time` time NOT NULL,
  `end_time` time NOT NULL,
  PRIMARY KEY (`course_id`)
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `courses`
--

LOCK TABLES `courses` WRITE;
/*!40000 ALTER TABLE `courses` DISABLE KEYS */;
INSERT INTO `courses` VALUES (1,'軟體工程',3,2,'2026-12-21','09:30:00','11:30:00'),(2,'資料庫管理系統',4,1,'2026-12-25','08:30:00','11:30:00'),(4,'會計學',4,2,'2027-01-30','13:00:00','15:00:00');
/*!40000 ALTER TABLE `courses` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `items`
--

DROP TABLE IF EXISTS `items`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `items` (
  `item_id` int NOT NULL AUTO_INCREMENT,
  `item_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `total_quantity` int NOT NULL,
  `available_quantity` int NOT NULL,
  PRIMARY KEY (`item_id`),
  UNIQUE KEY `unique_item` (`item_name`)
) ENGINE=InnoDB AUTO_INCREMENT=13 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `items`
--

LOCK TABLES `items` WRITE;
/*!40000 ALTER TABLE `items` DISABLE KEYS */;
INSERT INTO `items` VALUES (1,'投影機',5,5),(2,'麥克風',10,10),(3,'筆記型電腦',8,8),(4,'延長線',15,15),(9,'管371鑰匙',1,1),(10,'406鑰匙',1,1),(11,'428鑰匙',1,1),(12,'雷射筆',5,5);
/*!40000 ALTER TABLE `items` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `reservation_items`
--

DROP TABLE IF EXISTS `reservation_items`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `reservation_items` (
  `id` int NOT NULL AUTO_INCREMENT,
  `reservation_id` int NOT NULL,
  `item_id` int NOT NULL,
  `quantity` int NOT NULL,
  `borrowed_at` datetime DEFAULT NULL,
  `returned_at` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `reservation_id` (`reservation_id`),
  KEY `item_id` (`item_id`),
  CONSTRAINT `reservation_items_ibfk_1` FOREIGN KEY (`reservation_id`) REFERENCES `reservations` (`reservation_id`),
  CONSTRAINT `reservation_items_ibfk_2` FOREIGN KEY (`item_id`) REFERENCES `items` (`item_id`),
  CONSTRAINT `reservation_items_chk_1` CHECK ((`quantity` > 0))
) ENGINE=InnoDB AUTO_INCREMENT=33 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `reservation_items`
--

LOCK TABLES `reservation_items` WRITE;
/*!40000 ALTER TABLE `reservation_items` DISABLE KEYS */;
INSERT INTO `reservation_items` VALUES (1,3,1,1,'2026-12-13 02:52:59','2026-12-13 02:54:48'),(2,3,2,2,'2026-12-13 02:52:59','2026-12-13 02:54:48'),(3,3,3,1,'2026-12-13 02:52:59','2026-12-13 02:54:48'),(4,3,4,3,'2026-12-13 02:52:59','2026-12-13 02:54:48'),(5,4,1,2,NULL,NULL),(6,4,2,2,NULL,NULL),(7,4,3,1,NULL,NULL),(8,4,4,2,NULL,NULL),(9,5,1,2,'2026-12-13 03:34:14','2026-12-13 03:34:21'),(10,5,2,2,'2026-12-13 03:34:14','2026-12-13 03:34:21'),(11,5,3,1,'2026-12-13 03:34:14','2026-12-13 03:34:21'),(12,5,4,3,'2026-12-13 03:34:14','2026-12-13 03:34:21'),(13,6,1,1,'2026-12-13 03:35:57','2026-12-13 03:36:01'),(14,6,2,2,'2026-12-13 03:35:57','2026-12-13 03:36:01'),(15,6,3,2,'2026-12-13 03:35:57','2026-12-13 03:36:01'),(16,6,4,5,'2026-12-13 03:35:57','2026-12-13 03:36:01'),(17,7,1,1,'2026-12-13 05:50:17','2026-12-13 05:50:20'),(18,7,2,2,'2026-12-13 05:50:17','2026-12-13 05:50:20'),(19,7,3,1,'2026-12-13 05:50:17','2026-12-13 05:50:20'),(20,7,4,2,'2026-12-13 05:50:17','2026-12-13 05:50:20'),(21,8,1,1,'2026-12-13 17:49:40','2026-12-13 17:49:43'),(22,8,2,1,'2026-12-13 17:49:40','2026-12-13 17:49:43'),(23,8,3,1,'2026-12-13 17:49:40','2026-12-13 17:49:43'),(24,8,4,1,'2026-12-13 17:49:40','2026-12-13 17:49:43'),(25,9,1,2,NULL,NULL),(26,9,2,2,NULL,NULL),(27,9,3,2,NULL,NULL),(28,9,4,3,NULL,NULL),(29,9,10,1,NULL,NULL),(30,11,1,1,'2026-12-17 00:10:42','2026-12-17 00:10:46'),(31,11,2,1,'2026-12-17 00:10:42','2026-12-17 00:10:46'),(32,11,3,1,'2026-12-17 00:10:42','2026-12-17 00:10:46');
/*!40000 ALTER TABLE `reservation_items` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `reservations`
--

DROP TABLE IF EXISTS `reservations`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `reservations` (
  `reservation_id` int NOT NULL AUTO_INCREMENT,
  `applicant_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `student_id` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `room_id` int DEFAULT NULL,
  `reservation_date` date NOT NULL,
  `start_time` time NOT NULL,
  `end_time` time NOT NULL,
  `purpose` text COLLATE utf8mb4_unicode_ci,
  `status` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT 'pending',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `review_comment` text COLLATE utf8mb4_unicode_ci,
  PRIMARY KEY (`reservation_id`),
  KEY `room_id` (`room_id`),
  CONSTRAINT `reservations_ibfk_1` FOREIGN KEY (`room_id`) REFERENCES `rooms` (`room_id`),
  CONSTRAINT `reservations_chk_1` CHECK ((`end_time` > `start_time`))
) ENGINE=InnoDB AUTO_INCREMENT=12 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `reservations`
--

LOCK TABLES `reservations` WRITE;
/*!40000 ALTER TABLE `reservations` DISABLE KEYS */;
INSERT INTO `reservations` VALUES (1,'吳凱祐','113251027',1,'2026-12-18','13:30:00','16:20:00','軟體工程上課','approved','2026-12-12 14:58:00',NULL),(2,'吳凱祐','113251027',3,'2026-12-24','12:00:00','15:00:00','校務會議','approved','2026-12-12 15:51:13',NULL),(3,'吳凱祐','113251027',2,'2026-12-17','13:00:00','16:00:00','開會','approved','2026-12-12 17:01:23',NULL),(4,'吳凱祐','113251027',2,'2026-12-22','15:30:00','17:30:00','講座','rejected','2026-12-12 17:08:50',NULL),(5,'吳凱祐','113251027',3,'2026-12-30','14:30:00','16:30:00','講座','approved','2026-12-12 19:34:02',NULL),(6,'吳凱祐','113251027',2,'2027-01-01','14:30:00','23:30:00','新年派對','approved','2026-12-12 19:35:43',NULL),(7,'吳凱祐','113251027',3,'2027-01-12','12:00:00','18:00:00','校務行政會議','approved','2026-12-12 21:11:46',''),(8,'吳凱祐','113251027',1,'2027-01-20','12:00:00','15:30:00','審核','approved','2026-12-12 21:49:59','審核123'),(9,'吳凱祐','113251027',1,'2026-12-30','10:00:00','12:00:00','跨年舞會','rejected','2026-12-16 14:17:09',''),(10,'吳凱祐','113251027',1,'2026-12-23','10:00:00','12:00:00','跨年舞會','rejected','2026-12-16 14:27:04',''),(11,'吳凱祐','113251027',2,'2026-12-22','00:00:00','14:00:00','軟體工程Demo','approved','2026-12-16 16:02:19','器材 2:00前要還回來');
/*!40000 ALTER TABLE `reservations` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `rooms`
--

DROP TABLE IF EXISTS `rooms`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `rooms` (
  `room_id` int NOT NULL AUTO_INCREMENT,
  `room_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `location` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `capacity` int DEFAULT NULL,
  `status` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT 'available',
  `image_url` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `interior_image` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `panorama_image` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  PRIMARY KEY (`room_id`),
  UNIQUE KEY `unique_room` (`room_name`,`location`)
) ENGINE=InnoDB AUTO_INCREMENT=8 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `rooms`
--

LOCK TABLES `rooms` WRITE;
/*!40000 ALTER TABLE `rooms` DISABLE KEYS */;
INSERT INTO `rooms` VALUES (1,'406','管理學院4樓',20,'available','images/406cover.jpg','images/406.jpg','images/406_360.png'),(2,'428','管理學院4樓',30,'available','images/428cover.jpg','images/428cut.jpg','images/428_360.png'),(3,'管371','管理學院3樓',60,'available','images/371cover.jpg','images/371inside.jpg','images/371_360.png');
/*!40000 ALTER TABLE `rooms` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `users`
--

DROP TABLE IF EXISTS `users`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `users` (
  `user_id` int NOT NULL AUTO_INCREMENT,
  `username` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `password_hash` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `name` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `role` enum('student','admin','teacher') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'student',
  `account_status` enum('approved','pending','rejected') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'approved',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `users`
--

LOCK TABLES `users` WRITE;
/*!40000 ALTER TABLE `users` DISABLE KEYS */;
INSERT INTO `users` VALUES (1,'student','scrypt:32768:8:1$sDDrDRrLhd7Za8ZO$d77f2732014c5402e76b0b839c979c081e1cdc669fa4c20b0639ea19819d1416198964a24e9d53fda1acdfabcdb54e912bad33aa59ef4ee63d1c6025f653c266','學生','student','approved'),(2,'admin','scrypt:32768:8:1$rV54NqL5D6dytAyh$3a467c2111c613be536698a8f6afc83bae4982ce01e48183f44d3246dc11a81a74695d3ecc14dc600c56c13fcccd4521cc3228c09a140dd7ccceeeac4620a930','管理員','admin','approved'),(3,'teacher','scrypt:32768:8:1$KFLBeLMkcKpBLfQ6$d65455222f21b9b64b8229141ccd02cb37ab86481c3f0a8dd9a6c6928127cc1e87c232e1474034cee29dad3d5dc3781f0cc5feec5ec87cdfa1ec5d174ce4fc25','測試老師','teacher','approved'),(4,'teacher2','scrypt:32768:8:1$15vQmZFQyuI65ZKE$8ce97efda2d54af9604198e58b318e57a65f86c6c4f71b7429abce06537f2686131a2754c41e06fc2719c8bbd15c621c4d7006cfbbc91961d50993dc9f2716ec','測試老師二','teacher','approved'),(5,'student2','scrypt:32768:8:1$iZYWYaWr0MUjCsy0$ac82c0c9d918b80d5898f70e3e0e30c1a6ae39b10ee3cb5d988929bc5f59855b111449130c4babdf9430a9ba4af4c3026edfe9b070f176478c47f67e01339350','測試學生二','student','approved'),(6,'student3','scrypt:32768:8:1$B2AXGnxyXoP5AVvd$94d726452df9b1d30f390212bde8efde7762395ac4f1fdb19ad119e0148d1824a440567c1c4d1fda1f59b5dd0c6d4341770e0d3867740d2371ea84435c803e49','測試學生三','student','rejected');
/*!40000 ALTER TABLE `users` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-17  1:49:46
