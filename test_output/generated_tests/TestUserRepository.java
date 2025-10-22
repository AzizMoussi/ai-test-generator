import org.example.Repository.UserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;

public class UserRepositoryIntegrationTest {

    private UserRepository userRepository;

    @BeforeEach
    void setUp() {
        userRepository = new UserRepository();
    }

    @Test
    void saveAndExists_shouldPersistAndCheckEmail() {
        String email = "test@example.com";
        String password = "password123";

        userRepository.save(email, password);

        assertTrue(userRepository.exists(email));
    }

    @Test
    void saveAndFindPassword_shouldRetrieveCorrectPassword() {
        String email = "test@example.com";
        String password = "password123";

        userRepository.save(email, password);
        Optional<String> retrievedPassword = userRepository.findPassword(email);

        assertTrue(retrievedPassword.isPresent());
        assertEquals(password, retrievedPassword.get());
    }

    @Test
    void exists_shouldReturnFalseForNonExistingEmail() {
        assertFalse(userRepository.exists("nonexistent@example.com"));
    }

    @Test
    void findPassword_shouldReturnEmptyOptionalForNonExistingEmail() {
        Optional<String> retrievedPassword = userRepository.findPassword("nonexistent@example.com");
        assertFalse(retrievedPassword.isPresent());
    }

    @Test
    void count_shouldReturnCorrectNumberOfUsers() {
        assertEquals(0, userRepository.count());

        userRepository.save("test1@example.com", "password");
        assertEquals(1, userRepository.count());

        userRepository.save("test2@example.com", "password");
        assertEquals(2, userRepository.count());
    }

    @Test
    void save_shouldOverwriteExistingEmail() {
        String email = "test@example.com";
        userRepository.save(email, "password");
        userRepository.save(email, "newPassword");

        Optional<String> retrievedPassword = userRepository.findPassword(email);
        assertTrue(retrievedPassword.isPresent());
        assertEquals("newPassword", retrievedPassword.get());
        assertEquals(1, userRepository.count());
    }
}